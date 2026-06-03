"""
18comic.vip / 禁漫天堂 适配器
需要代理 + DrissionPage 过 Cloudflare 验证

支持：
- 单本下载：/photo/{album_id}
- 整部下载：/album/{album_id}
- 搜索下载：输入漫画名关键词搜索
"""

import base64
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

import requests
from bs4 import BeautifulSoup

from src.sites.base import BaseSite, register_site
from src.utils import log, sanitize_filename, ensure_dir
import config


@register_site
class Comic18Site(BaseSite):
    """18comic.vip (禁漫天堂) 漫画网站适配器"""

    SITE_KEYWORDS = ['18comic', 'jmcomic', '禁漫']

    BASE_URL = 'https://18comic.vip'
    CDN_BASE = 'https://cdn-msp3.18comic.vip'

    def __init__(self):
        self.session = None
        self._browser = None
        self._cookies = None
        self._proxy = self._detect_proxy()

    def _detect_proxy(self):
        """自动检测本地代理"""
        # 优先检测socks5代理（对18comic更稳定）
        for port in [7890, 1080, 10809, 7891, 10810, 2080]:
            for proto in ['socks5h', 'socks5', 'http']:
                try:
                    s = requests.Session()
                    s.proxies = {'http': f'{proto}://127.0.0.1:{port}',
                                 'https': f'{proto}://127.0.0.1:{port}'}
                    s.get('https://httpbin.org/ip', timeout=5)
                    proxy = f'{proto}://127.0.0.1:{port}'
                    log('INFO', f'检测到代理: {proxy}')
                    return proxy
                except Exception:
                    pass
        return None

    def _ensure_session(self):
        """确保有带Cloudflare cookies的session及浏览器实例"""
        if self.session and self._cookies and self._browser:
            return True

        if not self._proxy:
            log('ERROR', '未检测到代理，18comic.vip 需要代理才能访问')
            return False

        try:
            from DrissionPage import ChromiumPage, ChromiumOptions
        except ImportError:
            log('ERROR', '需要安装 DrissionPage: pip install DrissionPage')
            return False

        log('INFO', '正在通过浏览器获取Cloudflare验证...')
        co = ChromiumOptions()
        # DrissionPage需要http代理格式，socks5也支持
        dp_proxy = self._proxy
        if dp_proxy.startswith('socks5h://'):
            dp_proxy = dp_proxy.replace('socks5h://', 'socks5://')
        co.set_argument(f'--proxy-server={dp_proxy}')
        co.headless(False)

        try:
            page = ChromiumPage(co)
            page.get(f'{self.BASE_URL}/')
            for i in range(20):
                time.sleep(2)
                if self._cf_passed(page):
                    break

            cookies = page.cookies()
            cookie_dict = {}
            for c in cookies:
                name = c.get('name', '')
                value = c.get('value', '')
                if name and value:
                    cookie_dict[name] = value

            if not cookie_dict.get('cf_clearance'):
                log('WARNING', '未获取到 cf_clearance cookie')

            self._cookies = cookie_dict
            # 保留浏览器实例用于后续页面请求（避免TLS指纹检测）
            self._browser = page

        except Exception as e:
            try:
                page.quit()
            except:
                pass
            log('ERROR', f'浏览器验证失败: {str(e)}')
            return False

        # 创建带cookies的requests session（用于图片下载）
        self.session = requests.Session()
        self.session.proxies = {'http': self._proxy, 'https': self._proxy}
        self.session.headers.update({
            'User-Agent': config.DEFAULT_HEADERS.get('User-Agent', ''),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-TW,zh;q=0.9,en;q=0.8',
        })
        for name, value in self._cookies.items():
            self.session.cookies.set(name, value, domain='18comic.vip')

        log('SUCCESS', 'Cloudflare验证通过')
        return True

    def _close_browser(self):
        """关闭浏览器实例"""
        if self._browser:
            try:
                self._browser.quit()
            except:
                pass
            self._browser = None

    def _fetch_page(self, url):
        """获取页面HTML - 使用浏览器以避免TLS指纹检测"""
        if not self._ensure_session():
            return None
        try:
            # 使用浏览器直接导航到目标页面（已通过CF验证）
            self._browser.get(url)
            for i in range(20):
                time.sleep(1)
                if self._cf_passed(self._browser):
                    break

            html = self._browser.html
            if html and len(html) > 500:
                return html

            log('WARNING', '浏览器获取页面内容为空，尝试回退到requests...')
            resp = self.session.get(url, timeout=30)
            if resp.status_code == 200:
                return resp.text
            log('ERROR', f'页面请求失败: HTTP {resp.status_code}')
            return None
        except Exception as e:
            log('ERROR', f'页面请求异常: {str(e)}')
            # 如果浏览器失败，尝试重置并重试
            self._close_browser()
            self.session = None
            self._cookies = None
            return None

    def detect_url_type(self, url):
        """检测URL类型"""
        if re.search(r'/photo/\d+$', url.rstrip('/')):
            return 'chapter'
        elif re.search(r'/album/\d+', url):
            return 'catalog'
        return 'unknown'

    def download(self, url, output_dir=None):
        """下载漫画"""
        output_dir = output_dir or config.OUTPUT_DIR
        ensure_dir(output_dir)

        try:
            url_type = self.detect_url_type(url)
            if url_type == 'catalog':
                return self._download_whole_manga(url, output_dir)
            elif url_type == 'chapter':
                return self._download_single_chapter(url, output_dir)
            else:
                return {
                    'success': False, 'title': '', 'output_path': '',
                    'page_count': 0, 'file_size': 0,
                    'message': '无法识别URL类型',
                }
        finally:
            self._close_browser()

    # ---- 搜索功能 ----

    def search(self, keyword, output_dir=None):
        """按关键词搜索漫画并下载"""
        output_dir = output_dir or config.OUTPUT_DIR
        candidates = self.search_candidates(keyword)

        if not candidates:
            return {
                'success': False, 'title': keyword, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': f'未找到匹配 "{keyword}" 的漫画',
                'found': False,
            }

        target = candidates[0]
        log('SUCCESS', f'找到漫画: {target["title"]} (共 {len(candidates)} 个匹配)')
        result = self.download(target['url'], output_dir)
        result['found'] = True
        return result

    def search_candidates(self, keyword):
        """搜索漫画，返回按匹配优先级排序的候选列表"""
        html = self._fetch_page(f'{self.BASE_URL}/search/photos?search_query={requests.utils.quote(keyword)}&main_tag=0')
        if not html:
            return []

        soup = BeautifulSoup(html, 'html.parser')
        kw_lower = keyword.lower()
        kw_words = set(kw_lower.split())

        candidates = []
        seen = set()
        for a in soup.find_all('a', href=re.compile(r'/album/\d+')):
            href = a['href']
            match = re.match(r'/album/(\d+)', href)
            if not match:
                continue
            album_id = match.group(1)
            if album_id in seen:
                continue
            seen.add(album_id)

            # 提取标题: 优先从href slug, 然后从文本, 然后从img alt
            title = a.get_text(strip=True).replace('\n', ' ').strip()
            if not title or len(title) <= 2:
                img = a.find('img')
                if img:
                    title = img.get('alt', '') or img.get('title', '')
            if not title or len(title) <= 2:
                slug_match = re.match(r'/album/\d+/([^/]+)', href)
                if slug_match:
                    title = slug_match.group(1).replace('-', ' ')

            if not title or len(title) <= 2:
                continue

            title_lower = title.lower()
            title_words = set(title_lower.split())

            if title_lower == kw_lower:
                match_type = 'exact'
            elif kw_words and kw_words.issubset(title_words):
                match_type = 'all_words'
            elif title_lower.startswith(kw_lower):
                match_type = 'starts_with'
            else:
                match_type = 'contains'

            candidates.append({
                'title': title,
                'album_id': album_id,
                'url': f'{self.BASE_URL}/album/{album_id}',
                'match_type': match_type,
            })

        match_order = {'exact': 0, 'all_words': 1, 'starts_with': 2, 'contains': 3}
        candidates.sort(key=lambda c: match_order.get(c['match_type'], 99))

        exact_or_all = [c for c in candidates if c['match_type'] in ('exact', 'all_words')]
        starts = [c for c in candidates if c['match_type'] == 'starts_with']
        fuzzy = [c for c in candidates if c['match_type'] == 'contains']

        if exact_or_all:
            return exact_or_all
        if starts:
            return starts[:5]
        return fuzzy[:5]

    # ---- 整部漫画下载 ----

    def _download_whole_manga(self, album_url, output_dir):
        """下载整部漫画（从album页获取所有话）"""
        log('INFO', f'开始解析漫画系列: {album_url}')

        html = self._fetch_page(album_url)
        if not html:
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '无法访问系列页面',
            }

        soup = BeautifulSoup(html, 'html.parser')

        # 提取标题
        h1 = soup.find('h1')
        manga_title = h1.get_text(strip=True) if h1 else '未知漫画'
        # 清理标题
        manga_title = re.sub(r'\s*[-|]\s*禁漫天堂.*$', '', manga_title).strip()
        log('SUCCESS', f'漫画: {manga_title}')

        # 提取章节列表
        chapters = []
        seen = set()
        for a in soup.find_all('a', href=re.compile(r'/photo/\d+')):
            href = a['href']
            match = re.match(r'/photo/(\d+)', href)
            if not match:
                continue
            photo_id = match.group(1)
            if photo_id in seen:
                continue
            seen.add(photo_id)

            ch_text = a.get_text(strip=True).replace('\n', ' ').strip()
            # 过滤非章节链接
            if not ch_text or '開始' in ch_text or '阅读' in ch_text:
                ch_text = f'第{photo_id}话'

            ch_url = f'{self.BASE_URL}/photo/{photo_id}'
            chapters.append((ch_text, ch_url))

        if not chapters:
            return {
                'success': False, 'title': manga_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '未找到章节列表',
            }

        # 排序：按话数排序
        def sort_key(item):
            m = re.search(r'第(\d+)話', item[0])
            return int(m.group(1)) if m else 0
        chapters.sort(key=sort_key)

        log('INFO', f'共找到 {len(chapters)} 话')

        success_count = 0
        total_size = 0
        skipped_count = 0
        for i, (ch_title, ch_url) in enumerate(chapters, 1):
            log('INFO', f'下载 [{i}/{len(chapters)}]: {ch_title}')
            result = self._download_single_chapter(ch_url, output_dir, manga_name=manga_title)
            if result['success']:
                success_count += 1
                total_size += result['file_size']
                if result.get('skipped'):
                    skipped_count += 1
            if i < len(chapters):
                time.sleep(config.REQUEST_DELAY)

        return {
            'success': success_count > 0,
            'title': manga_title,
            'output_path': output_dir,
            'page_count': success_count,
            'file_size': total_size,
            'message': f'成功 {success_count}/{len(chapters)} 话 (跳过 {skipped_count} 话)',
        }

    # ---- 单话下载 ----

    def _download_single_chapter(self, photo_url, output_dir, manga_name=None):
        """下载单话漫画"""
        log('INFO', f'开始解析: {photo_url}')

        # 从URL提取album_id
        match = re.search(r'/photo/(\d+)', photo_url)
        if not match:
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '无法解析URL',
            }
        album_id = match.group(1)

        html = self._fetch_page(photo_url)
        if not html:
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '页面获取失败',
            }

        soup = BeautifulSoup(html, 'html.parser')

        # 提取标题
        title_tag = soup.find('title')
        if title_tag:
            chapter_title = title_tag.get_text(strip=True)
            chapter_title = re.sub(r'\s*[-|]\s*禁漫天堂.*$', '', chapter_title).strip()
            chapter_title = re.sub(r'\s*H漫.*$', '', chapter_title).strip()
        else:
            chapter_title = f'photo_{album_id}'

        # 提取漫画名
        if not manga_name:
            manga_name = self._extract_manga_name(soup, chapter_title)

        # 提取页数
        page_select = soup.find('select', id='pageselect')
        if page_select:
            total_pages = len(page_select.find_all('option'))
        else:
            total_pages = len(re.findall(r'/media/photos/' + album_id + r'/\d+\.webp', html))

        if total_pages == 0:
            return {
                'success': False, 'title': chapter_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '未找到图片',
            }

        log('SUCCESS', f'解析成功: {chapter_title} ({total_pages}张)')

        # 设置输出目录
        if manga_name:
            manga_dir = os.path.join(output_dir, sanitize_filename(manga_name))
        else:
            manga_dir = output_dir
        ensure_dir(manga_dir)

        # 检查PDF是否已存在
        safe_title = sanitize_filename(chapter_title)
        pdf_path = os.path.join(manga_dir, f"{safe_title}.pdf")
        if os.path.exists(pdf_path):
            file_size = os.path.getsize(pdf_path)
            return {
                'success': True, 'title': chapter_title,
                'output_path': pdf_path, 'page_count': 0,
                'file_size': file_size, 'message': '已存在，跳过', 'skipped': True,
            }

        # 从HTML中提取 page_arr（图片顺序）和CDN域名
        page_arr = self._extract_page_arr(html)
        cdn_base = self._extract_cdn_host(html)

        # 构建图片URL列表（按 page_arr 顺序，而非自然数字顺序）
        image_urls = []
        if page_arr and len(page_arr) == total_pages:
            for fname in page_arr:
                img_url = f'{cdn_base}/media/photos/{album_id}/{fname}'
                image_urls.append(img_url)
        else:
            # page_arr 提取失败，回退到自然顺序
            if page_arr:
                log('WARNING', f'page_arr 数量({len(page_arr)})与总页数({total_pages})不匹配，使用自然顺序')
            else:
                log('WARNING', '未找到 page_arr，使用自然顺序')
            for i in range(1, total_pages + 1):
                img_url = f'{cdn_base}/media/photos/{album_id}/{i:05d}.webp'
                image_urls.append(img_url)

        # 下载图片（含descramble反扰乱）
        temp_chapter_dir = os.path.join(config.TEMP_DIR, safe_title)
        ensure_dir(temp_chapter_dir)

        # 可选：使用浏览器直接捕获 canvas（绕过 descramble 公式问题）
        use_browser_capture = getattr(config, 'USE_BROWSER_CAPTURE_18COMIC', False)
        if use_browser_capture and self._browser:
            downloaded_paths = self._capture_images_from_browser(
                image_urls, temp_chapter_dir, photo_url, album_id, total_pages)
        else:
            downloaded_paths = self._download_images(
                image_urls, temp_chapter_dir, photo_url, album_id)
        if not downloaded_paths:
            return {
                'success': False, 'title': chapter_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '图片下载失败',
            }

        # 生成PDF
        try:
            from src.pdf_generator import PDFGenerator
            pdf_gen = PDFGenerator(manga_dir)
            pdf_filename = f"{safe_title}.pdf"
            success = pdf_gen.create_pdf(downloaded_paths, pdf_filename)

            if success:
                pdf_path = os.path.join(manga_dir, pdf_filename)
                file_size = os.path.getsize(pdf_path)
                # 清理临时文件
                self._cleanup_temp(temp_chapter_dir)
                return {
                    'success': True, 'title': chapter_title,
                    'output_path': pdf_path, 'page_count': len(downloaded_paths),
                    'file_size': file_size, 'message': f'PDF生成成功',
                }
            else:
                return {
                    'success': False, 'title': chapter_title, 'output_path': '',
                    'page_count': 0, 'file_size': 0,
                    'message': 'PDF生成失败',
                }
        except Exception as e:
            log('ERROR', f'PDF生成异常: {str(e)}')
            return {
                'success': False, 'title': chapter_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': f'PDF生成异常: {str(e)}',
            }

    @staticmethod
    def _cf_passed(page):
        """检查Cloudflare验证是否已通过（同时检查标题和页面内容）"""
        title = page.title.lower() if page.title else ''
        # 检查标题
        for kw in ['just a moment', '请稍候', 'challenge', 'cf-', 'verifying']:
            if kw in title:
                return False
        # 检查页面正文文本（某些CF页面标题不变但内容显示验证中）
        try:
            body_text = page.ele('tag:body').text[:200].lower() if page.ele('tag:body') else ''
        except:
            body_text = ''
        for kw in ['安全验证', 'verifying', 'checking your browser', 'ddos', 'cf-browser-verify',
                    '正在验证', '验证您是', '自动程序', '安全服务防护']:
            if kw in body_text:
                return False
        return True

    @staticmethod
    def _extract_page_arr(html):
        """从HTML中提取 page_arr（图片文件名顺序列表）"""
        import json as _json
        m = re.search(r'var page_arr\s*=\s*(\[[^\]]+\]);', html)
        if not m:
            return None
        try:
            return _json.loads(m.group(1))
        except (_json.JSONDecodeError, ValueError):
            return None

    @staticmethod
    def _extract_cdn_host(html):
        """从HTML中提取CDN域名"""
        # 优先从 cdnImgHost 提取
        m = re.search(r"cdnImgHost['\"]?\s*:\s*['\"]([^'\"]+)['\"]", html)
        if m:
            return m.group(1)
        # 回退: 从 data-original 提取
        m = re.search(r'data-original="(https://[^"]+?/media/photos/\d+/\d+\.webp)"', html)
        if m:
            return re.match(r'(https://[^/]+)', m.group(1)).group(1)
        # 最后回退到默认CDN
        return 'https://cdn-msp3.18comic.vip'

    @staticmethod
    def _extract_manga_name(soup, chapter_title):
        """从页面提取漫画名"""
        # 从标题中提取
        if '|' in chapter_title:
            parts = chapter_title.split('|')
            return parts[0].strip()
        if '-' in chapter_title and '第' not in chapter_title[:5]:
            parts = chapter_title.split('-')
            return parts[0].strip()
        # 从h1获取
        h1 = soup.find('h1')
        if h1:
            name = h1.get_text(strip=True)
            name = re.sub(r'\s*[-|]\s*禁漫天堂.*$', '', name).strip()
            return name
        return None

    # ---- 图片下载 ----

    def _download_images(self, image_urls, temp_dir, referer_url, album_id=None):
        """下载所有图片并反扰乱"""
        if not self._ensure_session():
            return []

        downloaded = []
        total = len(image_urls)

        for i, img_url in enumerate(image_urls, 1):
            ext = '.webp'
            img_path = os.path.join(temp_dir, f'{i:03d}{ext}')

            if os.path.exists(img_path) and os.path.getsize(img_path) > 2000:
                log('INFO', f'图片已存在 [{i}/{total}]')
                downloaded.append(img_path)
                continue

            log('INFO', f'下载图片 [{i}/{total}]')

            raw_data = None
            for attempt in range(config.MAX_RETRIES):
                try:
                    headers = {
                        'Referer': referer_url,
                        'Accept': 'image/webp,image/*,*/*;q=0.8',
                    }
                    resp = self.session.get(img_url, headers=headers, timeout=config.REQUEST_TIMEOUT)

                    if resp.status_code == 200 and len(resp.content) > 2000:
                        raw_data = resp.content
                        break
                    elif resp.status_code == 403:
                        log('WARNING', f'403 被拒，可能需要重新验证 (尝试 {attempt+1})')
                        time.sleep(config.RETRY_DELAY * (attempt + 1))
                    else:
                        log('WARNING', f'HTTP {resp.status_code} (尝试 {attempt+1})')
                        time.sleep(config.RETRY_DELAY)
                except Exception as e:
                    log('WARNING', f'下载失败 (尝试 {attempt+1}): {str(e)}')
                    time.sleep(config.RETRY_DELAY * (attempt + 1))

            if raw_data is None:
                log('ERROR', f'图片 {i} 下载失败，跳过')
                continue

            # 反扰乱图片（18comic像素行乱序恢复）
            if album_id:
                # 从URL提取原始文件名
                filename = img_url.rsplit('/', 1)[-1]  # e.g. "00001.webp"
                try:
                    from src.descramble import descramble_image
                    raw_data = descramble_image(raw_data, album_id, filename)
                except ImportError:
                    log('WARNING', 'descramble模块不可用，保留乱序图片')
                except Exception as e:
                    log('WARNING', f'反扰乱失败 [{filename}]: {e}，保留乱序图片')

            with open(img_path, 'wb') as f:
                f.write(raw_data)
            downloaded.append(img_path)

        return downloaded

    def _capture_images_from_browser(self, image_urls, temp_dir, photo_url,
                                     album_id, total_pages):
        """通过浏览器页面捕获 canvas 渲染后的正确图片（绕过 descramble 公式）"""
        downloaded = []
        total = len(image_urls)
        log('INFO', f'浏览器捕获模式: 共 {total} 张图片')

        if not self._browser:
            log('ERROR', '浏览器实例不可用，回退到下载+descramble模式')
            return self._download_images(image_urls, temp_dir, photo_url, album_id)

        browser = self._browser

        # 确保浏览器在章节页面上
        if photo_url not in (browser.url or ''):
            browser.get(photo_url)
            time.sleep(3)

        # 等待所有图片加载并descramble
        log('INFO', '等待图片加载和反扰乱...')
        max_wait = min(30 + total * 2, 120)  # 最多等2分钟
        waited = 0
        last_ready = 0

        while waited < max_wait:
            time.sleep(2)
            waited += 2
            try:
                js_check = """
                var imgs = document.querySelectorAll('img[id*="album_photo"]');
                var ready = 0;
                for (var i = 0; i < imgs.length; i++) {
                    var canvas = imgs[i].nextElementSibling;
                    if (canvas && canvas.tagName === 'CANVAS' && canvas.width > 0) {
                        ready++;
                    }
                }
                return JSON.stringify({ready: ready, total: imgs.length});
                """
                result = browser.run_js(js_check)
                import json as _json
                info = _json.loads(result)
                ready = info.get('ready', 0)
                img_count = info.get('total', 0)

                if ready == last_ready and ready >= img_count and img_count > 0:
                    log('SUCCESS', f'全部 {ready}/{img_count} 张图片已descramble')
                    break
                if ready != last_ready:
                    log('INFO', f'已descramble: {ready}/{img_count} (等待中...)')
                last_ready = ready
            except Exception as e:
                log('WARNING', f'检查状态失败: {e}')

        # 滚动页面以触发懒加载
        try:
            browser.run_js('window.scrollTo(0, document.body.scrollHeight);')
            time.sleep(2)
            browser.run_js('window.scrollTo(0, 0);')
            time.sleep(1)
        except:
            pass

        # 捕获所有 canvas
        log('INFO', '开始捕获 canvas 数据...')
        for i, img_url in enumerate(image_urls):
            ext = '.webp'
            img_path = os.path.join(temp_dir, f'{i+1:03d}{ext}')

            if os.path.exists(img_path) and os.path.getsize(img_path) > 2000:
                log('INFO', f'图片已存在 [{i+1}/{total}]')
                downloaded.append(img_path)
                continue

            log('INFO', f'捕获图片 [{i+1}/{total}]')

            try:
                js_capture = f"""
                var imgs = document.querySelectorAll('img[id*="album_photo"]');
                if (imgs.length > {i}) {{
                    var img = imgs[{i}];
                    var canvas = img.nextElementSibling;
                    if (canvas && canvas.tagName === 'CANVAS' && canvas.width > 0) {{
                        return canvas.toDataURL('image/webp', 0.92);
                    }}
                }}
                return null;
                """
                b64_data = browser.run_js(js_capture)

                if b64_data and b64_data.startswith('data:'):
                    raw_data = base64.b64decode(b64_data.split(',', 1)[1])
                    if len(raw_data) > 2000:
                        with open(img_path, 'wb') as f:
                            f.write(raw_data)
                        downloaded.append(img_path)
                        log('SUCCESS', f'捕获成功 [{i+1}/{total}] ({len(raw_data)} bytes)')
                    else:
                        log('WARNING', f'数据太小 [{i+1}]: {len(raw_data)}B，尝试直接下载')
                        # 回退：直接下载原图 + descramble
                        raw_data = self._download_single_image(img_url, photo_url)
                        if raw_data:
                            from src.descramble import descramble_image
                            filename = img_url.rsplit('/', 1)[-1]
                            raw_data = descramble_image(raw_data, album_id, filename)
                            with open(img_path, 'wb') as f:
                                f.write(raw_data)
                            downloaded.append(img_path)
                else:
                    log('WARNING', f'canvas 不可用 [{i+1}]，尝试直接下载')
                    raw_data = self._download_single_image(img_url, photo_url)
                    if raw_data:
                        from src.descramble import descramble_image
                        filename = img_url.rsplit('/', 1)[-1]
                        raw_data = descramble_image(raw_data, album_id, filename)
                        with open(img_path, 'wb') as f:
                            f.write(raw_data)
                        downloaded.append(img_path)

            except Exception as e:
                log('WARNING', f'捕获失败 [{i+1}]: {e}')

        return downloaded

    def _download_single_image(self, img_url, referer_url):
        """下载单张图片（用于浏览器捕获回退）"""
        for attempt in range(config.MAX_RETRIES):
            try:
                headers = {
                    'Referer': referer_url,
                    'Accept': 'image/webp,image/*,*/*;q=0.8',
                }
                resp = self.session.get(img_url, headers=headers,
                                        timeout=config.REQUEST_TIMEOUT)
                if resp.status_code == 200 and len(resp.content) > 2000:
                    return resp.content
            except Exception:
                pass
            time.sleep(config.RETRY_DELAY * (attempt + 1))
        return None

    @staticmethod
    def _cleanup_temp(temp_dir):
        """清理临时目录"""
        import shutil
        try:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
        except Exception as e:
            log('WARNING', f'清理临时文件失败: {str(e)}')
