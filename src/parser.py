"""
页面解析器模块 - 解析漫画页面，提取图片URL
"""

import re
import requests
from bs4 import BeautifulSoup
from src.utils import log, get_headers

class ComicParser:
    """漫画页面解析器"""
    
    def __init__(self, config):
        self.config = config
        self.session = requests.Session()
        self.session.trust_env = False
    
    def parse_chapter(self, url):
        """解析漫画章节页面，提取图片URL列表"""
        log('INFO', f'开始解析页面: {url}')
        
        headers = get_headers(
            self.config['DEFAULT_HEADERS'],
            Referer=url
        )
        
        try:
            response = self.session.get(
                url,
                headers=headers,
                timeout=self.config['REQUEST_TIMEOUT']
            )
            response.raise_for_status()
            response.encoding = 'utf-8'
            
            soup = BeautifulSoup(response.text, 'html.parser')
            title = self._extract_title(soup, url)
            log('INFO', f'章节标题: {title}')
            
            image_urls = self._extract_image_urls(soup, response.text, url)
            
            if not image_urls:
                log('WARNING', '未找到图片URL，尝试从JavaScript提取...')
                image_urls = self._extract_image_urls_from_scripts(response.text, url)
            
            if image_urls:
                log('SUCCESS', f'成功提取 {len(image_urls)} 张图片URL')
                return {
                    'title': title,
                    'image_urls': image_urls,
                    'success': True
                }
            else:
                log('ERROR', '无法提取图片URL')
                return {
                    'title': title,
                    'image_urls': [],
                    'success': False
                }
        
        except Exception as e:
            log('ERROR', f'解析页面失败: {str(e)}')
            return {
                'title': '',
                'image_urls': [],
                'success': False
            }
    
    def _extract_title(self, soup, url):
        """提取章节标题"""
        title_selectors = ['h1.comic-title', 'h1', 'title', '.chapter-title', '[class*="title"]']
        for selector in title_selectors:
            element = soup.select_one(selector)
            if element:
                title = element.get_text(strip=True)
                if title and title != '漫画':
                    return title
        
        match = re.search(r'/([^/]+)/(\d+)_(\d+)\.html', url)
        if match:
            return f"{match.group(1)}_第{match.group(3)}话"
        return '未知章节'
    
    def _extract_image_urls(self, soup, html, base_url):
        """从HTML中提取图片URL"""
        image_urls = []
        
        # 方法1: img标签
        img_tags = soup.find_all('img')
        for img in img_tags:
            src = img.get('src') or img.get('data-src') or img.get('data-original')
            if src and self._is_valid_image_url(src):
                image_urls.append(src)
        
        # 方法2: amp-img标签（包子漫画使用）
        amp_img_tags = soup.find_all('amp-img')
        for amp_img in amp_img_tags:
            src = amp_img.get('src') or amp_img.get('data-src')
            if src and self._is_valid_image_url(src):
                image_urls.append(src)
        
        # 方法3: amp-state JSON
        amp_states = soup.find_all('amp-state')
        for state in amp_states:
            script = state.find('script', type='application/json')
            if script:
                try:
                    import json
                    data = json.loads(script.string)
                    if isinstance(data, dict) and 'url' in data:
                        url = data['url']
                        if self._is_valid_image_url(url):
                            image_urls.append(url)
                except (json.JSONDecodeError, TypeError):
                    pass
        
        # 去重保持顺序
        seen = set()
        unique_urls = []
        for url in image_urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)
        return unique_urls
    
    def _extract_image_urls_from_scripts(self, html, base_url):
        """从JavaScript代码中提取图片URL"""
        image_urls = []
        patterns = [
            r'var\s+\w+\s*=\s*\[(.*?)\]',
            r'images\s*:\s*\[(.*?)\]',
            r'src\s*:\s*\[(.*?)\]',
            r'"(https?://[^"]+\.(?:jpg|jpeg|png|webp))"',
        ]
        for pattern in patterns:
            matches = re.findall(pattern, html, re.DOTALL)
            for match in matches:
                urls = re.findall(r'https?://[^\s"\']+\.(?:jpg|jpeg|png|webp)', match)
                image_urls.extend(urls)
        
        seen = set()
        unique_urls = []
        for url in image_urls:
            if url not in seen and self._is_valid_image_url(url):
                seen.add(url)
                unique_urls.append(url)
        return unique_urls
    
    def _is_valid_image_url(self, url):
        """检查是否为有效的漫画图片URL"""
        if not url:
            return False
        url_lower = url.lower()
        # 排除非漫画内容：推荐封面、图标、占位图等
        invalid_keywords = [
            'loading', 'placeholder', 'default', 'avatar', 'logo',
            '/cover/', '/favicon', '/icon', '/banner', '/ads',
            'static-tw.baozimh.com/cover',  # 包子漫画推荐封面
            'apple-icon', 'android-icon',
        ]
        for keyword in invalid_keywords:
            if keyword in url_lower:
                return False
        # 漫画内容图片应来自CDN域名
        valid_cdn_patterns = ['bzcdn', 'baozicdn', '/scomic/', '/comic/']
        if any(p in url_lower for p in valid_cdn_patterns):
            return True
        # 其他图片需要包含图片扩展名
        image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif']
        for ext in image_extensions:
            if ext in url_lower:
                return True
        return False
    
    def close(self):
        if self.session:
            self.session.close()
