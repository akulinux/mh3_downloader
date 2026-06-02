"""
cn.dzmanga.com 适配器 - 漫画网站
从漫画页面提取图片URL，下载并合成PDF

支持：
- 单话下载：/comic/chapter/xxx/0_800.html
- 整部下载：/comic/xxx/
- 搜索下载：输入漫画名关键词搜索
"""

import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

import requests
from bs4 import BeautifulSoup

from src.sites.base import BaseSite, register_site
from src.utils import log, sanitize_filename, ensure_dir
from src.parser import ComicParser
from src.downloader import ImageDownloader
from src.pdf_generator import PDFGenerator
import config


@register_site
class DzMangaSite(BaseSite):
    """cn.dzmanga.com 漫画网站适配器"""

    SITE_KEYWORDS = ['dzmanga.com', 'bzcdn.net', 'twmanga.com', 'baozimh.com']

    # 章节页域名（twmanga）和目录页域名（baozimh）不同
    CHAPTER_BASE = 'https://www.twmanga.com'
    CATALOG_BASE = 'https://www.baozimh.com'

    def __init__(self):
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update({
            'User-Agent': config.DEFAULT_HEADERS.get('User-Agent', ''),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'close',
        })

    def detect_url_type(self, url):
        """检测URL类型"""
        if '/comic/chapter/' in url:
            return 'chapter'
        elif '/comic/' in url:
            return 'catalog'
        return 'unknown'

    def download(self, url, output_dir=None):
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
        catalog_url = f'{self.CATALOG_BASE}/comic/{target["slug"]}'
        result = self.download(catalog_url, output_dir)
        result['found'] = True
        return result

    def search_candidates(self, keyword):
        """搜索漫画，返回按匹配优先级排序的候选列表

        Returns:
            list: [{'title': str, 'slug': str, 'url': str, 'match_type': str}]
                  match_type: exact / all_words / starts_with / contains
        """
        raw_results = self._search_manga(keyword)
        if not raw_results:
            return []

        kw_lower = keyword.lower()
        kw_words = set(kw_lower.split())

        candidates = []
        for r in raw_results:
            title_lower = r['title'].lower()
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
                'title': r['title'],
                'slug': r['slug'],
                'url': f'{self.CATALOG_BASE}/comic/{r["slug"]}',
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

    def _search_manga(self, keyword):
        """搜索漫画 — 使用 baozimh.com 搜索（twmanga.com 搜索不可用）

        Returns:
            list: [{'title': str, 'slug': str}]
        """
        url = f'{self.CATALOG_BASE}/search?q={requests.utils.quote(keyword)}'

        try:
            resp = self.session.get(url, timeout=30)
            resp.encoding = 'utf-8'
            soup = BeautifulSoup(resp.text, 'html.parser')

            results = []
            seen_slugs = set()
            for a in soup.find_all('a', href=True):
                href = a['href']
                match = re.match(r'/comic/([a-zA-Z0-9_-]+)/?$', href)
                if match:
                    slug = match.group(1)
                    if slug in seen_slugs or slug == 'sitemap':
                        continue
                    title = a.get_text(strip=True)
                    if not title or len(title) <= 4:
                        continue
                    seen_slugs.add(slug)
                    results.append({'title': title, 'slug': slug})
            return results
        except Exception as e:
            log('ERROR', f'搜索失败: {str(e)}')
            return []

    # ---- 整部漫画下载 ----

    def _download_whole_manga(self, catalog_url, output_dir):
        """下载整部漫画"""
        log('INFO', f'开始解析漫画目录: {catalog_url}')

        try:
            if catalog_url.endswith('/'):
                catalog_url = catalog_url.rstrip('/')
            headers = dict(self.session.headers)
            headers['Referer'] = f'{self.CATALOG_BASE}/'
            resp = self.session.get(catalog_url, headers=headers, timeout=30)
            resp.encoding = 'utf-8'
            soup = BeautifulSoup(resp.text, 'html.parser')
        except Exception as e:
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': f'目录页访问失败: {str(e)}',
            }

        # 提取漫画名
        title_tag = soup.find('title')
        if title_tag:
            manga_title = re.sub(r'\s*[-–—]\s*包子漫画\s*$', '', title_tag.get_text(strip=True))
            manga_title = re.sub(r'^[^\w\u4e00-\u9fff]+', '', manga_title).strip()
        else:
            h1 = soup.find('h1')
            manga_title = h1.get_text(strip=True) if h1 else '未知漫画'

        log('SUCCESS', f'漫画: {manga_title}')

        # 提取章节列表
        chapters = []
        seen = set()
        for a in soup.find_all('a', href=True):
            href = a['href']
            m = re.search(r'page_direct\?.*?comic_id=([^&]+)&section_slot=(\d+)&chapter_slot=(\d+)', href)
            if m:
                slug, section, chapter = m.group(1), m.group(2), m.group(3)
                ch_url = f'{self.CHAPTER_BASE}/comic/chapter/{slug}/{section}_{chapter}.html'
                ch_title = a.get_text(strip=True)
                if ch_url not in seen and ch_title and ch_title != '收藏':
                    seen.add(ch_url)
                    chapters.append((ch_title, ch_url))
            elif '/chapter/' in href:
                ch_title = a.get_text(strip=True)
                if href.startswith('http'):
                    ch_url = re.sub(r'https?://[^/]+', self.CHAPTER_BASE, href)
                elif href.startswith('/'):
                    ch_url = f'{self.CHAPTER_BASE}{href}'
                else:
                    ch_url = f'{self.CHAPTER_BASE}/{href}'
                if ch_url not in seen:
                    seen.add(ch_url)
                    chapters.append((ch_title, ch_url))

        if chapters:
            chapters.reverse()

        if not chapters:
            return {
                'success': False, 'title': manga_title, 'output_path': '',
                'page_count': 0, 'file_size': 0,
                'message': '未找到章节列表',
            }

        log('INFO', f'共找到 {len(chapters)} 话')

        success_count = 0
        total_size = 0
        for i, (ch_title, ch_url) in enumerate(chapters, 1):
            log('INFO', f'下载 [{i}/{len(chapters)}]: {ch_title}')
            result = self._download_single_chapter(ch_url, output_dir, manga_name=manga_title)
            if result['success']:
                success_count += 1
                total_size += result['file_size']
            if i < len(chapters):
                time.sleep(config.REQUEST_DELAY)

        return {
            'success': success_count > 0,
            'title': manga_title,
            'output_path': output_dir,
            'page_count': success_count,
            'file_size': total_size,
            'message': f'成功 {success_count}/{len(chapters)} 话',
        }

    # ---- 单话下载 ----

    def _download_single_chapter(self, url, output_dir, manga_name=None):
        """下载单话漫画"""
        parser = ComicParser({
            'DEFAULT_HEADERS': config.DEFAULT_HEADERS,
            'REQUEST_TIMEOUT': config.REQUEST_TIMEOUT,
            'REQUEST_DELAY': config.REQUEST_DELAY,
        })

        downloader = ImageDownloader({
            'IMAGE_HEADERS': dict(config.IMAGE_HEADERS),
            'REQUEST_TIMEOUT': config.REQUEST_TIMEOUT,
            'REQUEST_DELAY': config.REQUEST_DELAY,
            'MAX_RETRIES': config.MAX_RETRIES,
            'RETRY_DELAY': config.RETRY_DELAY,
            'LAST_URL': url,
        })

        try:
            parse_result = parser.parse_chapter(url)
            if not parse_result['success'] or not parse_result['image_urls']:
                return {
                    'success': False, 'title': parse_result.get('title', ''),
                    'output_path': '', 'page_count': 0, 'file_size': 0,
                    'message': '解析页面失败',
                }

            chapter_title = parse_result['title']
            image_urls = self._clean_image_urls(parse_result['image_urls'])
            log('SUCCESS', f'解析成功: {chapter_title} ({len(image_urls)}张)')

            if not manga_name:
                manga_name = self._extract_manga_name(chapter_title)
            if manga_name:
                manga_dir = os.path.join(output_dir, sanitize_filename(manga_name))
            else:
                manga_dir = output_dir
            ensure_dir(manga_dir)

            safe_title = sanitize_filename(chapter_title)
            pdf_path = os.path.join(manga_dir, f"{safe_title}.pdf")
            if os.path.exists(pdf_path):
                file_size = os.path.getsize(pdf_path)
                return {
                    'success': True, 'title': chapter_title,
                    'output_path': pdf_path, 'page_count': 0,
                    'file_size': file_size, 'message': '已存在，跳过', 'skipped': True,
                }

            temp_chapter_dir = os.path.join(config.TEMP_DIR, safe_title)
            ensure_dir(temp_chapter_dir)

            downloaded_paths = downloader.download_images(image_urls, temp_chapter_dir, chapter_title)
            if not downloaded_paths:
                return {
                    'success': False, 'title': chapter_title, 'output_path': '',
                    'page_count': 0, 'file_size': 0, 'message': '图片下载失败',
                }

            pdf_filename = f"{safe_title}.pdf"
            pdf_generator = PDFGenerator(manga_dir)
            success = pdf_generator.create_pdf(downloaded_paths, pdf_filename)

            if success:
                pdf_path = os.path.join(manga_dir, pdf_filename)
                file_size = os.path.getsize(pdf_path)
                try:
                    for p in downloaded_paths:
                        if os.path.exists(p):
                            os.remove(p)
                    if os.path.exists(temp_chapter_dir) and not os.listdir(temp_chapter_dir):
                        os.rmdir(temp_chapter_dir)
                except:
                    pass
                return {
                    'success': True, 'title': chapter_title,
                    'output_path': pdf_path, 'page_count': len(downloaded_paths),
                    'file_size': file_size, 'message': f'PDF生成成功',
                }
            else:
                return {
                    'success': False, 'title': chapter_title, 'output_path': '',
                    'page_count': 0, 'file_size': 0, 'message': 'PDF生成失败',
                }

        except Exception as e:
            log('ERROR', f'DzManga下载异常: {str(e)}')
            return {
                'success': False, 'title': '', 'output_path': '',
                'page_count': 0, 'file_size': 0, 'message': str(e),
            }
        finally:
            try:
                parser.close()
            except:
                pass
            try:
                downloader.close()
            except:
                pass

    @staticmethod
    def _extract_manga_name(chapter_title):
        """从章节标题提取漫画名

        标题格式: "761 回信 - 一人之下 - 包子漫畫"
        返回: "一人之下"
        """
        if ' - ' in chapter_title:
            parts = chapter_title.split(' - ')
            if len(parts) >= 2:
                return parts[1].strip()
        return None

    @staticmethod
    def _clean_image_urls(urls):
        """清洗图片URL：替换CDN域名去水印，修正路径

        包子漫画CDN规则：
        - bzcdn.net: 偶数页返回带水印低分辨率(800px宽)
        - baozicdn.com: 所有图片无水印高清(1200px宽)
        - 图片路径必须为 /scomic/，/comic/ 路径返回404
        """
        cleaned = []
        for url in urls:
            # 替换CDN域名: bzcdn.net → baozicdn.com
            url = re.sub(r'([cs]\d+\.)bzcdn\.net', r'\1baozicdn.com', url)
            # 修正路径: /comic/ → /scomic/
            url = url.replace('/comic/', '/scomic/')
            cleaned.append(url)
        return cleaned
