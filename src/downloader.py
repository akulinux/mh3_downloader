"""
图片下载器模块 - 下载漫画图片，支持重试和自动调试
"""

import os
import time
import requests
from src.utils import log, get_headers, random_delay, format_file_size

class ImageDownloader:
    """图片下载器"""
    
    def __init__(self, config):
        self.config = config
        self.session = requests.Session()
        self.session.trust_env = False
        self.download_count = 0
        self.failed_urls = []
    
    def download_images(self, image_urls, output_dir, chapter_title):
        """下载所有图片到指定目录"""
        if not image_urls:
            log('ERROR', '图片URL列表为空')
            return []
        
        from src.utils import ensure_dir
        ensure_dir(output_dir)
        log('INFO', f'开始下载 {len(image_urls)} 张图片到: {output_dir}')
        
        downloaded_paths = []
        self.failed_urls = []
        
        for index, url in enumerate(image_urls, 1):
            file_ext = self._get_file_extension_from_url(url)
            filename = f"{index:03d}{file_ext}"
            file_path = os.path.join(output_dir, filename)

            if os.path.exists(file_path) and os.path.getsize(file_path) > 5000:
                log('INFO', f'图片已存在，跳过 [{index}/{len(image_urls)}]: {filename}')
                downloaded_paths.append(file_path)
                continue

            log('INFO', f'下载进度: [{index}/{len(image_urls)}] {url}')
            success, file_path = self._download_single_image(url, output_dir, index)
            
            if success:
                downloaded_paths.append(file_path)
                self.download_count += 1
            else:
                self.failed_urls.append(url)
                log('WARNING', f'下载失败: {url}')
            
            if index < len(image_urls):
                random_delay(self.config['REQUEST_DELAY'], self.config['REQUEST_DELAY'] * 2)
        
        success_count = len(downloaded_paths)
        total_count = len(image_urls)
        log('INFO', f'下载完成: 成功 {success_count}/{total_count}')
        
        if self.failed_urls:
            log('WARNING', f'失败 {len(self.failed_urls)} 张，将尝试重新下载...')
            self._retry_failed_downloads(output_dir, downloaded_paths)
        
        return downloaded_paths
    
    def _download_single_image(self, url, output_dir, index, retry=0):
        """下载单张图片"""
        try:
            headers = get_headers(
                self.config['IMAGE_HEADERS'],
                Referer=self.config.get('LAST_URL', 'https://www.twmanga.com/')
            )
            
            response = self.session.get(
                url, headers=headers,
                timeout=self.config['REQUEST_TIMEOUT'],
                stream=True
            )
            response.raise_for_status()
            
            file_ext = self._get_file_extension(url, response)
            filename = f"{index:03d}{file_ext}"
            file_path = os.path.join(output_dir, filename)
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            file_size = os.path.getsize(file_path)
            log('DEBUG', f'保存成功: {filename} ({format_file_size(file_size)})')
            
            if not self._validate_image(file_path):
                log('WARNING', f'图片可能损坏: {filename}')
                os.remove(file_path)
                return False, None
            
            return True, file_path
        
        except requests.exceptions.RequestException as e:
            log('ERROR', f'请求失败: {str(e)}')
            if retry < self.config['MAX_RETRIES']:
                return self._auto_debug_and_retry(url, output_dir, index, retry, e)
            return False, None
        except Exception as e:
            log('ERROR', f'下载失败: {str(e)}')
            if retry < self.config['MAX_RETRIES']:
                time.sleep(self.config['RETRY_DELAY'] * (retry + 1))
                return self._download_single_image(url, output_dir, index, retry + 1)
            return False, None
    
    def _auto_debug_and_retry(self, url, output_dir, index, retry, exception):
        """自动调试并重试"""
        log('WARNING', f'自动调试中... (尝试 {retry + 1}/{self.config["MAX_RETRIES"]})')
        if isinstance(exception, requests.exceptions.HTTPError):
            status_code = exception.response.status_code if hasattr(exception, 'response') else None
            if status_code == 403:
                log('DEBUG', '检测到403，尝试更新Referer...')
                self.config['IMAGE_HEADERS']['Referer'] = 'https://www.twmanga.com/comic/'
            elif status_code == 404:
                log('DEBUG', '检测到404，尝试修正URL...')
                url = self._try_fix_url(url)
        elif isinstance(exception, requests.exceptions.Timeout):
            log('DEBUG', '检测到超时，增加超时时间...')
            self.config['REQUEST_TIMEOUT'] *= 1.5
        
        time.sleep(self.config['RETRY_DELAY'] * (retry + 1))
        return self._download_single_image(url, output_dir, index, retry + 1)
    
    def _try_fix_url(self, url):
        """尝试修正图片URL"""
        import re
        cdn_domains = ['s1.bzcdn.net', 's2.bzcdn.net', 's1.baozicdn.com', 's2.baozicdn.com']
        for domain in cdn_domains:
            if domain not in url:
                new_url = re.sub(r'[cs]\d+\.(?:bzcdn|baozicdn)\.(?:net|com)', domain, url)
                if new_url != url:
                    log('DEBUG', f'尝试修正URL: {new_url}')
                    return new_url
        return url
    
    def _get_file_extension_from_url(self, url):
        import os
        url_path = url.split('?')[0]
        _, ext = os.path.splitext(url_path)
        if ext and ext.lower() in ['.jpg', '.jpeg', '.png', '.webp', '.gif']:
            return ext.lower()
        return '.jpg'
    
    def _get_file_extension(self, url, response):
        import os
        url_path = url.split('?')[0]
        _, ext = os.path.splitext(url_path)
        if ext and ext.lower() in ['.jpg', '.jpeg', '.png', '.webp', '.gif']:
            return ext.lower()
        content_type = response.headers.get('Content-Type', '')
        if 'image/jpeg' in content_type: return '.jpg'
        elif 'image/png' in content_type: return '.png'
        elif 'image/webp' in content_type: return '.webp'
        elif 'image/gif' in content_type: return '.gif'
        return '.jpg'
    
    def _validate_image(self, file_path):
        try:
            from PIL import Image
            file_size = os.path.getsize(file_path)
            if file_size < 1024:
                return False
            with Image.open(file_path) as img:
                img.verify()
                return True
        except Exception:
            return False
    
    def _retry_failed_downloads(self, output_dir, downloaded_paths):
        if not self.failed_urls:
            return
        log('INFO', f'开始重试 {len(self.failed_urls)} 张失败图片...')
        for url in self.failed_urls[:]:
            index = len(downloaded_paths) + 1
            success, file_path = self._download_single_image(url, output_dir, index)
            if success:
                downloaded_paths.append(file_path)
                self.failed_urls.remove(url)
    
    def close(self):
        if self.session:
            self.session.close()
