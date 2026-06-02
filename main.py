#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
漫画下载器 - 主程序入口
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.join(sys._MEIPASS, '.'))

if sys.platform == 'win32':
    os.system('')
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

from src.utils import log, sanitize_filename, ensure_dir
from src.parser import ComicParser
from src.downloader import ImageDownloader
from src.pdf_generator import PDFGenerator
import config


def main():
    """主函数"""
    log('INFO', '=' * 60)
    log('INFO', '漫画下载器 v0.5')
    log('INFO', '=' * 60)

    # 获取用户输入
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        log('INFO', '请输入漫画章节URL:')
        log('INFO', '示例: https://cn.dzmanga.com/comic/chapter/yirenzhixia-dongmantang/0_800.html')
        url = input('>> ').strip()

    if not url:
        log('ERROR', 'URL不能为空')
        return

    log('INFO', f'开始下载: {url}')

    # 初始化模块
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

    pdf_generator = PDFGenerator(config.OUTPUT_DIR)

    try:
        # 解析页面
        parse_result = parser.parse_chapter(url)
        if not parse_result['success'] or not parse_result['image_urls']:
            log('ERROR', '解析页面失败')
            return

        chapter_title = parse_result['title']
        image_urls = parse_result['image_urls']
        log('SUCCESS', f'解析成功: {chapter_title} ({len(image_urls)}张)')

        # 下载图片
        safe_title = sanitize_filename(chapter_title)
        temp_chapter_dir = os.path.join(config.TEMP_DIR, safe_title)
        ensure_dir(temp_chapter_dir)

        downloaded_paths = downloader.download_images(image_urls, temp_chapter_dir, chapter_title)
        if not downloaded_paths:
            log('ERROR', '图片下载失败')
            return

        # 生成PDF
        pdf_filename = f"{safe_title}.pdf"
        success = pdf_generator.create_pdf(downloaded_paths, pdf_filename)

        if success:
            pdf_path = os.path.join(config.OUTPUT_DIR, pdf_filename)
            file_size = os.path.getsize(pdf_path)
            # 清理临时文件
            try:
                for p in downloaded_paths:
                    if os.path.exists(p):
                        os.remove(p)
                if os.path.exists(temp_chapter_dir) and not os.listdir(temp_chapter_dir):
                    os.rmdir(temp_chapter_dir)
            except:
                pass
            log('SUCCESS', f'下载成功! PDF: {pdf_path} ({file_size/1024/1024:.2f} MB)')
        else:
            log('ERROR', 'PDF生成失败')

    except Exception as e:
        log('ERROR', f'程序异常: {str(e)}')
    finally:
        try:
            parser.close()
        except:
            pass
        try:
            downloader.close()
        except:
            pass


if __name__ == '__main__':
    main()
