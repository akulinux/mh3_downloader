"""
18comic.vip / 禁漫天堂 适配器
需要代理 + DrissionPage 过 Cloudflare 验证

v4.13 优化：
- Cookie 持久化：通过CF后保存cookie，后续运行复用，无需浏览器
- Requests 优先获取页面：cookie有效时用requests代替浏览器导航
- Headless 模式增强：支持无头模式 + mobile UA stealth
"""

import os
import re
import sys
import time
import shutil
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

import requests
from bs4 import BeautifulSoup
from PIL import Image

from src.sites.base import BaseSite, register_site
from src.utils import log, sanitize_filename, ensure_dir
import config


@register_site
class Comic18Site(BaseSite):
    """18comic.vip (禁漫天堂) 漫画网站适配器"""

    SITE_KEYWORDS = ['18comic', 'jmcomic', '禁漫']

    BASE_URL = 'https://18comic.vip'
    CDN_BASE = 'https://cdn-msp3.18comic.vip'

    # CDN 备用域名列表（按优先级）
    CDN_FALLBACKS = [
        "https://cdn-msp3.18comic.vip",
        "https://cdn-msp2.18comic.vip",
        "https://cdn-msp1.18comic.vip",
        "https://cdn-msp4.18comic.vip",
        "https://cdn-msp5.18comic.vip",
    ]

    COOKIE_CACHE = os.path.join(config.BASE_DIR, '.codebuddy', 'cookies_18comic.json')

    def __init__(self):
        self.session = None
        self._browser = None
        self._cookies = None
        self._browser_opened = False       # 标记本轮是否打开了浏览器
        self._proxy = self._detect_proxy()

    def _detect_proxy(self):
        """自动检测可访问18comic的本地代理"""
        for port in [7890, 7891, 10809, 1080, 10810, 2080]:
            for proto in ['socks5h', 'socks5', 'http']:
                try:
                    s = requests.Session()
                    proxy_url = f'{proto}://127.0.0.1:{port}'
                    s.proxies = {'http': proxy_url, 'https': proxy_url}
                    resp = s.get(f'{self.BASE_URL}/', timeout=8)
                    log('INFO', f'检测到代理: {proxy_url} (状态码:{resp.status_code})')
                    return proxy_url
                except Exception:
                    pass
        return None

    # ---- Cookie 持久化 ---- 

    def _save_cookies_to_disk(self):
        """将CF cookies持久化保存到磁盘"""
        if not self._cookies:
            return
        try:
            os.makedirs(os.path.dirname(self.COOKIE_CACHE), exist_ok=True)
            payload = {
                'cookies': self._cookies,
                'proxy': self._proxy,
                'saved_at': time.strftime('%Y-%m-%d %H:%M:%S'),
            }
            with open(self.COOKIE_CACHE, 'w', encoding='utf-8') as f:
                json.dump(payload, f, ensure_ascii=False)
            log('INFO', 'Cookie 已保存到磁盘，下次运行可直接复用')
        except Exception as e:
            log('WARNING', f'Cookie 保存失败: {e}')

    # ---- Session / 浏览器 ---- 

    def _ensure_session(self):
        """确保有可用浏览器session
        18comic CF 强绑定浏览器指纹，必须通过浏览器获取cookie。
        优化：默认隐藏窗口，off-screen 模式避免弹窗干扰。
        """
        if self.session and self._cookies and self._browser:
            return True

        if not self._proxy:
            log('ERROR', '未检测到代理，18comic.vip 需要代理才能访问')
            return False

        # 直接打开浏览器（避免无效的cookie持久化检测）
        return self._ensure_session_browser()

    def _verify_cookies(self, cookie_dict):
        """用 requests 快速验证 cookie 是否仍有效
        由于18comic CF cookie 与浏览器指纹强绑定，requests验证大概率失败。
        返回 False 会触发重新打开浏览器。
        """
        # 18comic 的 CF cookie 强绑定浏览器，requests 无法复用
        # 跳过 requests 验证，直接判定过期
        log('INFO', '18comic CF 需浏览器指纹，跳过 requests cookie 验证')
        return False

    def _build_requests_session(self):
        """用已有的cookies构建requests session（无需浏览器）"""
        self.session = requests.Session()
        self.session.proxies = {'http': self._proxy, 'https': self._proxy}
        self.session.headers.update({
            'User-Agent': config.DEFAULT_HEADERS.get('User-Agent', ''),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-TW,zh;q=0.9,en;q=0.8',
        })
        for name, value in self._cookies.items():
            self.session.cookies.set(name, value, domain='18comic.vip')

    def _ensure_session_browser(self):
        """通过浏览器获取Cloudflare cookies
        优化：使用 off-screen 窗口（移到屏幕外）代替真正的headless，
        避免CF检测到headless模式，同时用户看不到窗口弹窗。
        """
        try:
            from DrissionPage import ChromiumPage, ChromiumOptions
        except ImportError:
            log('ERROR', '需要安装 DrissionPage: pip install DrissionPage')
            return False

        use_headless = (hasattr(config, 'BROWSER_HEADLESS') and config.BROWSER_HEADLESS)
        use_visible = config.BROWSER_VISIBLE
        offscreen = (not use_visible and not use_headless)  # 默认：屏幕外

        co = ChromiumOptions()

        if use_headless:
            # 真无头模式（可能被CF拦截）
            log('INFO', '无头模式启动浏览器（可能触发CF检测）...')
            co.headless(True)
            co.set_argument('--window-size=1920,1080')
            ua = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            co.set_argument(f'--user-agent={ua}')
        elif offscreen:
            # 屏幕外模式：浏览器正常渲染但不显示在屏幕上
            log('INFO', '屏幕外模式启动浏览器（隐藏窗口，避免CF检测）...')
            co.set_argument('--window-size=800,600')
            co.set_argument('--window-position=-32000,-32000')
            # 隐藏自动测试标记
            co.set_argument('--disable-blink-features=AutomationControlled')
            co.set_argument('--disable-dev-shm-usage')
            co.set_argument('--no-first-run')
            co.set_argument('--no-default-browser-check')
            # 最小化启动
            co.set_argument('--start-minimized')
        else:
            # 可见模式
            log('INFO', '可见模式启动浏览器...')

        dp_proxy = self._proxy
        if dp_proxy.startswith('socks5h://'):
            dp_proxy = dp_proxy.replace('socks5h://', 'socks5://')
        co.set_argument(f'--proxy-server={dp_proxy}')

        self._browser_opened = True

        for cf_attempt in range(3):
            try:
                page = ChromiumPage(co)
                page.get(f'{self.BASE_URL}/')
                max_wait = config.CF_TIMEOUT // 2
                for i in range(max_wait):
                    time.sleep(2)
                    if self._cf_passed(page):
                        break

                time.sleep(3)

                cookies = page.cookies()
                cookie_dict = {}
                for c in cookies:
                    name = c.get('name', '')
                    value = c.get('value', '')
                    if name and value:
                        cookie_dict[name] = value

                if cookie_dict:
                    self._cookies = cookie_dict
                    self._browser = page
                    if not cookie_dict.get('cf_clearance'):
                        log('INFO', '代理IP已被CF信任，未触发challenge（无需cf_clearance）')
                    self._save_cookies_to_disk()
                    break
                else:
                    log('WARNING', f'未获取到任何cookie (尝试 {cf_attempt+1}/3)')
                    try:
                        page.quit()
                    except Exception:
                        pass
                    time.sleep(3)
                    continue

            except Exception as e:
                try:
                    page.quit()
                except Exception:
                    pass
                log('WARNING', f'浏览器验证尝试 {cf_attempt+1} 失败: {str(e)}')
                time.sleep(3)
                continue

        if not self._browser or not self._cookies:
            log('ERROR', '浏览器验证失败：无法创建浏览器会话')
            return False

        self._build_requests_session()
        if offscreen:
            log('SUCCESS', f'CF验证通过 (屏幕外模式，{len(self._cookies)} cookies)')
        else:
            log('SUCCESS', f'Cloudflare验证通过')
        return True

    def _close_browser(self):
        if self._browser:
            try:
                self._browser.quit()
            except Exception:
                pass
            self._browser = None

    def _fetch_page(self, url):
        """获取页面HTML
        优化：18comic CF cookie绑定浏览器指纹，requests无法复用。
        直接使用浏览器导航，跳过无效的requests尝试（省6-10秒）。
        """
        if not self._ensure_session():
            return None

        return self._fetch_with_browser(url)

    def _fetch_with_browser(self, url):
        """用浏览器获取页面 (回退方案)"""
        for nav_attempt in range(2):
            try:
                self._browser.get(url)
                for i in range(30):
                    time.sleep(1)
                    if self._cf_passed(self._browser):
                        break

                if not self._cf_passed(self._browser):
                    log('WARNING',
                        f'浏览器CF验证未通过 (尝试 {nav_attempt+1}/2)，刷新重试...')
                    time.sleep(3)
                    continue

                html = self._browser.html
                if html and len(html) > 500:
                    # CF通过后，更新cookies以备后续requests使用
                    self._update_cookies_from_browser()
                    return html

                log('WARNING',
                    f'浏览器获取页面内容为空 (尝试 {nav_attempt+1}/2)')
                time.sleep(3)
            except Exception as e:
                log('ERROR', f'浏览器页面请求异常 (尝试 {nav_attempt+1}): {str(e)}')
                time.sleep(3)
                if nav_attempt == 1:
                    self._close_browser()
                    self.session = None
                    self._cookies = None
                continue

        return None

    def _update_cookies_from_browser(self):
        """从浏览器同步最新cookies到requests session"""
        if not self._browser:
            return
        try:
            cookies = self._browser.cookies()
            new_cookies = {}
            for c in cookies:
                name = c.get('name', '')
                value = c.get('value', '')
                if name and value:
                    new_cookies[name] = value
                    self.session.cookies.set(name, value, domain='18comic.vip')
            if new_cookies:
                self._cookies = new_cookies
                self._save_cookies_to_disk()
        except Exception:
            pass

    def detect_url_type(self, url):
        if re.search(r'/photo/\d+$', url.rstrip('/')):
            return 'chapter'
        elif re.search(r'/album/\d+', url):
            return 'catalog'
        return 'unknown'

    def download(self, url, output_dir=None):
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
        html = self._fetch_page(
            f'{self.BASE_URL}/search/photos?search_query={requests.utils.quote(keyword)}&main_tag=0'
        )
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
        log('INFO', f'开始解析漫画系列: {album_url}')
        html = self._fetch_page(album_url)
        if not html:
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '无法访问系列页面',
            }

        soup = BeautifulSoup(html, 'html.parser')
        h1 = soup.find('h1')
        manga_title = h1.get_text(strip=True) if h1 else '未知漫画'
        manga_title = re.sub(r'\s*[-|]\s*禁漫天堂.*$', '', manga_title).strip()
        log('SUCCESS', f'漫画: {manga_title}')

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
        log('INFO', f'开始解析: {photo_url}')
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

        title_tag = soup.find('title')
        if title_tag:
            chapter_title = title_tag.get_text(strip=True)
            chapter_title = re.sub(r'\s*[-|]\s*禁漫天堂.*$', '', chapter_title).strip()
            chapter_title = re.sub(r'\s*H漫.*$', '', chapter_title).strip()
            chapter_title = chapter_title.rstrip('|- ')  # 清除尾部残留分隔符
        else:
            chapter_title = f'photo_{album_id}'

        if not manga_name:
            manga_name = self._extract_manga_name(soup, chapter_title)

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

        # 检查已存在
        safe_title = sanitize_filename(chapter_title)
        if config.SKIP_EXISTING:
            existing = self._check_existing(manga_dir, safe_title)
            if existing:
                return existing

        # 提取图片URL列表
        page_arr = self._extract_page_arr(html)
        cdn_base = self._extract_cdn_host(html)
        image_urls = self._build_image_urls(page_arr, total_pages, album_id, cdn_base)

        # 下载图片（多线程 + descramble）
        temp_chapter_dir = os.path.join(config.TEMP_DIR, safe_title)
        ensure_dir(temp_chapter_dir)

        downloaded_paths = self._download_images(
            image_urls, temp_chapter_dir, photo_url, album_id
        )
        if not downloaded_paths:
            return {
                'success': False, 'title': chapter_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '图片下载失败',
            }

        # 输出
        try:
            result = self._generate_output(downloaded_paths, manga_dir, safe_title,
                                           temp_chapter_dir)
            return result
        except Exception as e:
            log('ERROR', f'输出生成异常: {str(e)}')
            return {
                'success': False, 'title': chapter_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': f'输出生成异常: {str(e)}',
            }

    def _check_existing(self, manga_dir, safe_title):
        """检查已存在的输出文件"""
        for ext in ['.pdf', '.zip']:
            path = os.path.join(manga_dir, f"{safe_title}{ext}")
            if os.path.exists(path):
                file_size = os.path.getsize(path)
                log('INFO', f'文件已存在，跳过: {os.path.basename(path)}')
                return {
                    'success': True, 'title': safe_title,
                    'output_path': path, 'page_count': 0,
                    'file_size': file_size, 'message': '已存在，跳过', 'skipped': True,
                }
        return None

    def _build_image_urls(self, page_arr, total_pages, album_id, cdn_base):
        """构建图片URL列表"""
        image_urls = []
        if page_arr and len(page_arr) == total_pages:
            for fname in page_arr:
                image_urls.append(f'{cdn_base}/media/photos/{album_id}/{fname}')
        else:
            if page_arr:
                log('WARNING',
                    f'page_arr 数量({len(page_arr)})与总页数({total_pages})不匹配，使用自然顺序')
            else:
                log('WARNING', '未找到 page_arr，使用自然顺序')
            for i in range(1, total_pages + 1):
                image_urls.append(f'{cdn_base}/media/photos/{album_id}/{i:05d}.webp')
        return image_urls

    def _generate_output(self, image_paths, output_dir, safe_title, temp_dir):
        """根据配置生成最终输出"""
        output_format = config.OUTPUT_FORMAT
        results = []

        if output_format in ('pdf', 'both'):
            try:
                from src.pdf_generator import PDFGenerator
                pdf_gen = PDFGenerator(output_dir)
                pdf_filename = f"{safe_title}.pdf"
                if pdf_gen.create_pdf(image_paths, pdf_filename):
                    pdf_path = os.path.join(output_dir, pdf_filename)
                    file_size = os.path.getsize(pdf_path)
                    results.append(('PDF', pdf_path, file_size, len(image_paths)))
            except Exception as e:
                log('ERROR', f'PDF生成失败: {e}')

        if output_format in ('zip', 'both'):
            try:
                zip_filename = f"{safe_title}.zip"
                zip_path = os.path.join(output_dir, zip_filename)
                with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for img_path in image_paths:
                        zf.write(img_path, os.path.basename(img_path))
                file_size = os.path.getsize(zip_path)
                results.append(('ZIP', zip_path, file_size, len(image_paths)))
                log('SUCCESS', f'ZIP 打包成功: {zip_filename}')
            except Exception as e:
                log('ERROR', f'ZIP 打包失败: {e}')

        # 清理临时文件
        if not config.KEEP_IMAGES:
            self._cleanup_temp(temp_dir)

        if results:
            # 返回第一个成功的结果作为主要结果
            fmt, path, size, count = results[0]
            return {
                'success': True, 'title': safe_title,
                'output_path': path, 'page_count': count,
                'file_size': size, 'message': f'{fmt} 生成成功',
            }
        else:
            # 无输出格式成功，但图片已下载，保留图片
            return {
                'success': True, 'title': safe_title,
                'output_path': temp_dir, 'page_count': len(image_paths),
                'file_size': 0, 'message': '图片已下载（输出格式生成失败，保留原始图片）',
            }

    # ---- Cloudflare 检测 ----

    @staticmethod
    def _cf_passed(page):
        """检测 CF 是否通过"""
        title = page.title.lower() if page.title else ''
        for kw in ['just a moment', '请稍候', 'challenge', 'cf-', 'verifying',
                    'ddos', 'attention required', 'blocked']:
            if kw in title:
                return False
        try:
            body_text = page.ele('tag:body').text[:300].lower() if page.ele('tag:body') else ''
        except Exception:
            body_text = ''
        for kw in ['安全验证', 'verifying', 'checking your browser', 'ddos',
                    'cf-browser-verify', '正在验证', '验证您是', '自动程序',
                    '安全服务防护', 'challenge-error-text', 'cf-challenge',
                    'challenge-platform', '请稍候']:
            if kw in body_text:
                return False
        # 额外检查：页面HTML中是否有CF挑战脚本
        try:
            html_lower = page.html[:500].lower() if page.html else ''
        except Exception:
            html_lower = ''
        for kw in ['challenges.cloudflare.com', 'cf-chl', '/cdn-cgi/challenge',
                    'challenge-error-text']:
            if kw in html_lower:
                return False
        return True

    # ---- HTML 解析 ----

    @staticmethod
    def _extract_page_arr(html):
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
        m = re.search(r"cdnImgHost['\"]?\s*:\s*['\"]([^'\"]+)['\"]", html)
        if m:
            return m.group(1)
        m = re.search(r'data-original="(https://[^"]+?/media/photos/\d+/\d+\.webp)"', html)
        if m:
            return re.match(r'(https://[^/]+)', m.group(1)).group(1)
        return 'https://cdn-msp3.18comic.vip'

    @staticmethod
    def _extract_manga_name(soup, chapter_title):
        if '|' in chapter_title:
            parts = chapter_title.split('|')
            return parts[0].strip()
        if '-' in chapter_title and '第' not in chapter_title[:5]:
            parts = chapter_title.split('-')
            return parts[0].strip()
        h1 = soup.find('h1')
        if h1:
            name = h1.get_text(strip=True)
            name = re.sub(r'\s*[-|]\s*禁漫天堂.*$', '', name).strip()
            return name
        return None

    # ---- 多线程图片下载 ----

    def _download_images(self, image_urls, temp_dir, referer_url, album_id=None):
        """多线程并发下载图片并反扰乱"""
        if not self._ensure_session():
            return []

        total = len(image_urls)
        downloaded = {}  # index -> path
        failed_indices = set()
        lock = __import__('threading').Lock()

        # 先检查本地缓存
        cached = {}
        for i, img_url in enumerate(image_urls, 1):
            img_path = os.path.join(temp_dir, f'{i:03d}.webp')
            if os.path.exists(img_path) and os.path.getsize(img_path) > 2000:
                cached[i] = img_path

        if cached:
            log('INFO', f'本地缓存命中 {len(cached)}/{total} 张图片')
            downloaded.update(cached)

        # 需要下载的
        to_download = [(i, url) for i, url in enumerate(image_urls, 1) if i not in cached]
        if not to_download:
            return [downloaded[i] for i in sorted(downloaded.keys())]

        threads = max(1, min(config.DOWNLOAD_THREADS, len(to_download)))
        log('INFO', f'多线程下载: {len(to_download)} 张 ({threads} 线程)')

        def _download_one(idx, img_url):
            """下载单张图片（含重试和CDN切换）"""
            img_path = os.path.join(temp_dir, f'{idx:03d}.webp')

            # 尝试下载（含CDN域名切换）
            raw_data = self._download_with_fallback(img_url, referer_url, album_id)

            if raw_data is None:
                with lock:
                    failed_indices.add(idx)
                    log('ERROR', f'图片 [{idx}/{total}] 下载失败，跳过')
                return None

            # 反扰乱
            if album_id and config.DESCRAMBLE_ENABLED:
                filename = img_url.rsplit('/', 1)[-1]
                try:
                    from src.descramble import descramble_image
                    raw_data = descramble_image(raw_data, album_id, filename)
                except ImportError:
                    log('WARNING', 'descramble模块不可用，保留乱序图片')
                except Exception as e:
                    log('WARNING', f'反扰乱失败 [{filename}]: {e}，保留乱序图片')

            # 格式转换
            if config.IMAGE_FORMAT != 'original':
                raw_data = _convert_image_format(raw_data, config.IMAGE_FORMAT)

            with open(img_path, 'wb') as f:
                f.write(raw_data)

            with lock:
                downloaded[idx] = img_path
                log('INFO', f'下载 [{idx}/{total}] OK')

            return img_path

        with ThreadPoolExecutor(max_workers=threads) as executor:
            futures = {
                executor.submit(_download_one, idx, url): idx
                for idx, url in to_download
            }
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    idx = futures[future]
                    log('ERROR', f'图片 [{idx}] 线程异常: {e}')

        if failed_indices:
            log('WARNING',
                f'下载完成: {len(downloaded)}/{total}，缺失图片序号: {sorted(failed_indices)}')

        return [downloaded[i] for i in sorted(downloaded.keys())]

    def _download_with_fallback(self, img_url, referer_url, album_id=None):
        """下载单张图片，失败时切换CDN域名"""

        # 从URL提取路径部分
        path_match = re.search(r'/media/photos/\d+/.+\.webp', img_url)
        if not path_match:
            path_part = img_url.split('/', 3)[-1] if '//' in img_url else img_url
        else:
            path_part = path_match.group(0)

        # 尝试的CDN域名列表
        current_cdn = re.match(r'(https://[^/]+)', img_url)
        current_cdn = current_cdn.group(1) if current_cdn else ''
        domains = [current_cdn] if current_cdn else []
        if config.CDN_FALLBACK:
            for d in self.CDN_FALLBACKS:
                if d != current_cdn:
                    domains.append(d)

        last_error = None
        for cdn in domains:
            url = f'{cdn}{path_part}' if path_part.startswith('/') else f'{cdn}/{path_part}'
            raw_data = self._download_single_image(url, referer_url)
            if raw_data is not None:
                if cdn != current_cdn:
                    log('INFO', f'CDN 切换成功: {cdn}')
                return raw_data

        # 全部失败
        if last_error:
            log('ERROR', f'所有CDN尝试均失败: {last_error}')
        return None

    def _download_single_image(self, img_url, referer_url):
        """下载单张图片数据（含重试）"""
        filename = img_url.rsplit('/', 1)[-1]
        for attempt in range(config.MAX_RETRIES + 2):
            try:
                headers = {
                    'Referer': referer_url,
                    'Accept': 'image/webp,image/*,*/*;q=0.8',
                }
                resp = self.session.get(img_url, headers=headers,
                                        timeout=config.REQUEST_TIMEOUT)
                if resp.status_code == 200 and len(resp.content) > 2000:
                    return resp.content
                elif resp.status_code == 403:
                    log('WARNING', f'403 [{filename}] (尝试 {attempt+1})')
                    time.sleep(config.RETRY_DELAY * (attempt + 2))
                else:
                    log('WARNING', f'HTTP {resp.status_code} [{filename}] (尝试 {attempt+1})')
                    time.sleep(config.RETRY_DELAY)
            except Exception as e:
                log('WARNING', f'下载失败 [{filename}] (尝试 {attempt+1}): {e}')
                time.sleep(config.RETRY_DELAY * (attempt + 1))
        return None

    @staticmethod
    def _cleanup_temp(temp_dir):
        try:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
        except Exception as e:
            log('WARNING', f'清理临时文件失败: {str(e)}')


def _convert_image_format(image_data: bytes, fmt: str) -> bytes:
    """转换图片格式"""
    if fmt not in ('jpg', 'jpeg', 'png', 'webp'):
        return image_data
    try:
        img = Image.open(BytesIO(image_data))
        if img.mode in ('RGBA', 'P') and fmt in ('jpg', 'jpeg'):
            img = img.convert('RGB')
        output = BytesIO()
        save_fmt = 'JPEG' if fmt in ('jpg', 'jpeg') else fmt.upper()
        img.save(output, format=save_fmt, quality=95)
        return output.getvalue()
    except Exception as e:
        log('WARNING', f'图片格式转换失败: {e}')
        return image_data
