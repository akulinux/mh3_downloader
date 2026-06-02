"""
wujinhtbk.top 适配器 - 无尽漫画网站
从漫画网站抓取图片，生成PDF
"""

import os
import re
import time

import requests
from bs4 import BeautifulSoup

from src.sites.base import BaseSite, register_site
from src.utils import log, sanitize_filename, ensure_dir
import config


@register_site
class WuJinSite(BaseSite):
    """wujinhtbk.top 漫画网站适配器"""

    SITE_KEYWORDS = ['wujinhtbk.top', 'wujinhtbk']

    def __init__(self):
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({
            'User-Agent': config.DEFAULT_HEADERS.get('User-Agent', ''),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        })

    def detect_url_type(self, url):
        """检测URL类型"""
        if re.search(r'\?novel\d+/chapter\d+\.html', url):
            return 'chapter'
        elif re.search(r'\?novel\d+/?.*$', url):
            return 'catalog'
        return 'unknown'

    def download(self, url, output_dir=None):
        """下载漫画

        支持两种URL：
        - 目录页 (?novel6517/)：下载整部漫画所有章节（逐话生成PDF）
        - 章节页 (?novel6517/chapter0.html)：下载单话
        """
        output_dir = output_dir or config.OUTPUT_DIR
        ensure_dir(output_dir)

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

    # ---- 章节下载 ----

    def _download_single_chapter(self, chapter_url, output_dir, manga_name=None):
        """下载单话漫画"""
        log('INFO', f'开始解析章节: {chapter_url}')

        result = self._parse_chapter_page(chapter_url)
        if not result:
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '章节解析失败',
            }

        title, image_urls, manga_name_from_page = result
        manga_name = manga_name or manga_name_from_page

        chapter_num = self._extract_chapter_num(chapter_url)
        if chapter_num is not None and '第' not in title and '话' not in title:
            title = f"第{chapter_num + 1}话 - {title}"

        log('INFO', f'标题: {title}, 图片数: {len(image_urls)}')

        if manga_name:
            manga_dir = os.path.join(output_dir, sanitize_filename(manga_name))
        else:
            manga_dir = output_dir
        ensure_dir(manga_dir)

        # 检查PDF是否已存在
        safe_title = sanitize_filename(title)
        pdf_path = os.path.join(manga_dir, f"{safe_title}.pdf")
        if os.path.exists(pdf_path):
            file_size = os.path.getsize(pdf_path)
            log('INFO', f'已存在，跳过: {pdf_path}')
            return {
                'success': True, 'title': title,
                'output_path': pdf_path,
                'page_count': 0, 'file_size': file_size,
                'message': '已存在，跳过',
                'skipped': True,
            }

        # 下载图片
        temp_dir = os.path.join(config.TEMP_DIR, sanitize_filename(title))
        ensure_dir(temp_dir)

        image_paths = self._download_images(image_urls, temp_dir, chapter_url)
        if not image_paths:
            return {
                'success': False, 'title': title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '图片下载失败',
            }

        # 生成PDF
        pdf_path = self._generate_pdf(image_paths, title, safe_title, manga_dir)

        # 清理临时文件
        self._cleanup_temp(temp_dir)

        if pdf_path:
            file_size = os.path.getsize(pdf_path)
            return {
                'success': True, 'title': title,
                'output_path': pdf_path,
                'page_count': len(image_paths),
                'file_size': file_size,
                'message': f'共 {len(image_paths)} 页',
            }
        else:
            return {
                'success': False, 'title': title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': 'PDF生成失败',
            }

    # ---- 整部漫画下载 ----

    def _download_whole_manga(self, catalog_url, output_dir):
        """下载整部漫画"""
        log('INFO', f'开始解析漫画目录: {catalog_url}')

        resp = self.session.get(catalog_url, timeout=30)
        resp.encoding = self._detect_encoding(resp)
        soup = BeautifulSoup(resp.text, 'html.parser')

        manga_title = self._extract_manga_title(soup)
        log('SUCCESS', f'漫画: {manga_title}')

        chapters = self._extract_chapter_list(soup, catalog_url)
        if not chapters:
            return {
                'success': False, 'title': manga_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '未找到章节列表',
            }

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
                    log('INFO', f'[{i}/{len(chapters)}] 跳过(已存在): {result["output_path"]}')
                else:
                    log('SUCCESS', f'[{i}/{len(chapters)}] 完成: {result["output_path"]}')
            else:
                log('WARNING', f'[{i}/{len(chapters)}] 失败: {result["message"]}')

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

    # ---- 搜索功能 ----

    def search(self, keyword, output_dir=None):
        """按关键词搜索漫画并下载"""
        output_dir = output_dir or config.OUTPUT_DIR
        candidates = self.search_candidates(keyword)

        if not candidates:
            log('INFO', f'未找到匹配 "{keyword}" 的漫画')
            return {
                'success': False, 'title': keyword, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '未找到匹配的漫画',
                'found': False,
            }

        target = candidates[0]
        log('SUCCESS', f'找到漫画: {target["title"]} (共 {len(candidates)} 个匹配)')
        if len(candidates) > 1:
            for c in candidates:
                marker = ' ← 选中' if c == target else ''
                log('INFO', f'  - {c["title"]} ({c["match_type"]}){marker}')

        result = self.download(target['url'], output_dir)
        result['found'] = True
        return result

    def search_candidates(self, keyword):
        """搜索漫画，返回按匹配优先级排序的候选列表

        Returns:
            list: [{'title': str, 'url': str, 'match_type': str}]
                  match_type: exact / all_words / starts_with / contains
        """
        manga_list = self._fetch_manga_list()
        if not manga_list:
            return []

        kw_lower = keyword.lower()
        kw_words = set(kw_lower.split())

        candidates = []
        for nid, title in manga_list.items():
            title_lower = title.lower()
            title_words = set(title_lower.split())

            if title_lower == kw_lower:
                match_type = 'exact'
            elif kw_words and kw_words.issubset(title_words):
                match_type = 'all_words'
            elif title_lower.startswith(kw_lower):
                match_type = 'starts_with'
            elif kw_lower in title_lower:
                match_type = 'contains'
            else:
                continue  # 不匹配，跳过

            candidates.append({
                'title': title,
                'url': f'https://wujinhtbk.top/?novel{nid}/',
                'match_type': match_type,
            })

        # 按优先级排序
        match_order = {'exact': 0, 'all_words': 1, 'starts_with': 2, 'contains': 3}
        candidates.sort(key=lambda c: match_order.get(c['match_type'], 99))

        # 只保留精确/全词匹配；如果没有则保留前缀匹配；都没有才保留模糊匹配
        exact_or_all = [c for c in candidates if c['match_type'] in ('exact', 'all_words')]
        starts = [c for c in candidates if c['match_type'] == 'starts_with']
        fuzzy = [c for c in candidates if c['match_type'] == 'contains']

        if exact_or_all:
            return exact_or_all
        if starts:
            return starts[:5]
        return fuzzy[:5]

    def _fetch_manga_list(self):
        """从首页获取所有漫画列表"""
        try:
            resp = self.session.get('https://wujinhtbk.top/', timeout=30)
            resp.encoding = self._detect_encoding(resp)
            soup = BeautifulSoup(resp.text, 'html.parser')

            mangas = {}
            for a in soup.find_all('a', href=True):
                href = a['href']
                match = re.match(r'\?novel(\d+)/?$', href)
                if match:
                    title = a.get_text(strip=True)
                    novel_id = match.group(1)
                    if title and len(title) > 1 and novel_id not in mangas:
                        mangas[novel_id] = title
            return mangas
        except Exception as e:
            log('ERROR', f'获取漫画列表失败: {str(e)}')
            return {}

    # ---- 页面解析 ----

    def _parse_chapter_page(self, url):
        """解析章节页面，提取标题、图片URL列表和漫画名

        Returns:
            tuple: (title, [image_urls], manga_name) 或 None
        """
        for attempt in range(config.MAX_RETRIES):
            try:
                resp = self.session.get(url, timeout=config.REQUEST_TIMEOUT)
                resp.encoding = self._detect_encoding(resp)
                soup = BeautifulSoup(resp.text, 'html.parser')

                title = self._extract_chapter_title(soup)

                # 提取图片 - 在 div.chapter-content 内
                image_urls = []
                content_div = soup.select_one('div.chapter-content')
                if content_div:
                    # 方式1: img.comic_img
                    imgs = content_div.select('img.comic_img')
                    for img in imgs:
                        src = img.get('src') or img.get('data-src') or img.get('data-original') or ''
                        if src and self._is_comic_image(src):
                            image_urls.append(src)

                    # 方式2: img.responsive-image (懒加载)
                    if not image_urls:
                        imgs = content_div.select('img.responsive-image')
                        for img in imgs:
                            src = img.get('data-original') or img.get('data-src') or img.get('src') or ''
                            if src and self._is_comic_image(src):
                                image_urls.append(src)

                    # 方式3: 兜底 - 内容区所有img
                    if not image_urls:
                        imgs = content_div.find_all('img')
                        for img in imgs:
                            src = img.get('data-original') or img.get('data-src') or img.get('src') or ''
                            if src and self._is_comic_image(src):
                                image_urls.append(src)

                # 备用：整个页面查找
                if not image_urls:
                    for selector in ['img.comic_img', 'img.responsive-image']:
                        imgs = soup.select(selector)
                        for img in imgs:
                            src = img.get('data-original') or img.get('data-src') or img.get('src') or ''
                            if src and self._is_comic_image(src):
                                image_urls.append(src)

                if image_urls:
                    manga_name = self._extract_manga_name(soup)
                    return (title, image_urls, manga_name)

                log('WARNING', f'未找到图片 (尝试 {attempt+1}/{config.MAX_RETRIES})')
                time.sleep(config.RETRY_DELAY)

            except Exception as e:
                log('WARNING', f'解析失败 (尝试 {attempt+1}/{config.MAX_RETRIES}): {str(e)}')
                time.sleep(config.RETRY_DELAY * (attempt + 1))

        return None

    def _is_comic_image(self, src):
        """判断是否为漫画内容图片（排除UI图标等）"""
        skip_patterns = ['logo', 'icon', 'button', 'arrow', 'light-', 'reading', 'favicon']
        src_lower = src.lower()
        return not any(p in src_lower for p in skip_patterns)

    def _extract_manga_title(self, soup):
        """提取漫画标题"""
        h1 = soup.find('h1')
        if h1:
            return h1.get_text(strip=True)
        title = soup.title.string if soup.title else ''
        title = re.sub(r'[_\-].*漫画家.*$', '', title)
        return title.strip() or '未知漫画'

    def _extract_manga_name(self, soup):
        """从章节页面提取漫画名

        <title>格式: "第1话-破格演出的舞台劇_社团学姊_韩国漫画_漫画家"
        提取第二个下划线前的部分作为漫画名
        """
        title_el = soup.find('title')
        if title_el:
            raw = title_el.get_text(strip=True)
            parts = raw.split('_')
            if len(parts) >= 2:
                return parts[1].strip()
        h1 = soup.find('h1')
        if h1:
            return h1.get_text(strip=True)
        return None

    def _extract_chapter_title(self, soup):
        """提取章节标题（包含话数）"""
        title_el = soup.find('title')
        if title_el:
            raw = title_el.get_text(strip=True)
            raw = re.sub(r'_.*$', '', raw)
            if raw and len(raw) < 100:
                return raw.strip()
        h1 = soup.find('h1')
        if h1:
            return h1.get_text(strip=True)
        return '未知章节'

    def _extract_chapter_num(self, url):
        """从URL中提取章节编号"""
        match = re.search(r'chapter(\d+)', url)
        return int(match.group(1)) if match else None

    def _extract_chapter_list(self, soup, base_url):
        """提取章节列表，按章节号升序"""
        chapters = []

        links = soup.select('.list-chapter a')
        if not links:
            links = [a for a in soup.find_all('a', href=True)
                     if 'chapter' in a['href'].lower()]

        for link in links:
            href = link.get('href', '')
            title = link.get_text(strip=True)
            if href and title:
                full_url = self._make_absolute_url(href, base_url)
                chapters.append((title, full_url))

        def sort_key(item):
            match = re.search(r'chapter(\d+)', item[1])
            return int(match.group(1)) if match else 0

        chapters.sort(key=sort_key)
        return chapters

    # ---- 图片下载 ----

    def _download_images(self, image_urls, temp_dir, referer_url):
        """下载所有图片"""
        image_paths = []
        total = len(image_urls)

        for i, img_url in enumerate(image_urls, 1):
            ext = self._get_ext_from_url(img_url) or '.jpg'
            img_path = os.path.join(temp_dir, f'{i:03d}{ext}')

            if os.path.exists(img_path) and os.path.getsize(img_path) > 2000:
                log('INFO', f'图片已存在，跳过 [{i}/{total}]: {os.path.basename(img_path)}')
                image_paths.append(img_path)
                continue

            log('INFO', f'下载图片 [{i}/{total}]: {os.path.basename(img_url)}')

            for attempt in range(config.MAX_RETRIES):
                try:
                    headers = {
                        'Referer': referer_url,
                        'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
                    }

                    resp = self.session.get(img_url, headers=headers, timeout=config.REQUEST_TIMEOUT)

                    if resp.status_code == 200 and len(resp.content) > 2000:
                        ext = self._get_ext_from_url(img_url) or '.jpg'
                        img_path = os.path.join(temp_dir, f'{i:03d}{ext}')

                        with open(img_path, 'wb') as f:
                            f.write(resp.content)

                        image_paths.append(img_path)
                        break
                    elif resp.status_code == 403:
                        log('WARNING', f'403 被拒，尝试调整请求 (尝试 {attempt+1})')
                        time.sleep(config.RETRY_DELAY * (attempt + 1))
                    else:
                        log('WARNING', f'状态码 {resp.status_code}，图片过小 (尝试 {attempt+1})')
                        time.sleep(config.RETRY_DELAY)

                except Exception as e:
                    log('WARNING', f'下载失败 (尝试 {attempt+1}/{config.MAX_RETRIES}): {str(e)}')
                    time.sleep(config.RETRY_DELAY * (attempt + 1))

            if len(image_paths) < i:
                log('ERROR', f'图片 {i} 下载失败，跳过')

        return image_paths

    def _get_ext_from_url(self, url):
        """从URL提取图片扩展名"""
        path = url.split('?')[0]
        for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']:
            if path.lower().endswith(ext):
                return ext
        return '.jpg'

    # ---- PDF 生成 ----

    def _generate_pdf(self, image_paths, title, safe_title, output_dir):
        """将图片列表合成PDF"""
        try:
            from src.pdf_generator import PDFGenerator
            gen = PDFGenerator(output_dir)
            pdf_filename = f"{safe_title}.pdf"
            success = gen.create_pdf(image_paths, pdf_filename)
            if success:
                return os.path.join(output_dir, pdf_filename)
            return None
        except Exception as e:
            log('ERROR', f'PDF生成失败: {str(e)}')
            return None

    # ---- 工具方法 ----

    def _detect_encoding(self, resp):
        """自动检测响应编码"""
        content_type = resp.headers.get('Content-Type', '')
        if 'charset' in content_type:
            match = re.search(r'charset=([^\s;]+)', content_type)
            if match:
                return match.group(1).strip('"').strip("'")
        if resp.apparent_encoding:
            return resp.apparent_encoding
        return 'utf-8'

    def _make_absolute_url(self, href, base_url):
        """将相对URL转为绝对URL"""
        from urllib.parse import urljoin
        if href.startswith('http'):
            return href
        if href.startswith('?'):
            parsed = requests.utils.urlparse(base_url)
            return f"{parsed.scheme}://{parsed.netloc}/{href}"
        return urljoin(base_url, href)

    def _cleanup_temp(self, temp_dir):
        """清理临时目录"""
        import shutil
        try:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
        except Exception as e:
            log('WARNING', f'清理临时文件失败: {str(e)}')
