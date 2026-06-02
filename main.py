#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
漫画下载器 - 统一入口
根据URL自动识别网站类型，路由到对应适配器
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

from src.utils import log
from src.sites.base import get_site_for_url, list_supported_sites
import config


def is_url(text):
    """判断输入是否为URL"""
    return text.startswith('http://') or text.startswith('https://')


def search_all_sites(keyword):
    """在所有支持搜索的站点中搜索漫画"""
    from src.sites.dzmanga import DzMangaSite
    from src.sites.wujinhtbk import WuJinSite

    results = []
    for site_cls in [DzMangaSite, WuJinSite]:
        try:
            site = site_cls()
            log('INFO', f'在 {site_cls.__name__} 中搜索 "{keyword}"...')
            result = site.search(keyword)
            if result.get('found') or result.get('success'):
                results.append((site, result))
        except Exception as e:
            log('WARNING', f'{site_cls.__name__} 搜索失败: {str(e)}')
    return results


def main():
    """主函数"""
    log('INFO', '=' * 60)
    log('INFO', '漫画下载器 v1.4')
    log('INFO', '=' * 60)

    sites = list_supported_sites()
    log('INFO', f'已支持 {len(sites)} 个网站:')
    for name, keywords in sites:
        log('INFO', f'  - {name}: {", ".join(keywords)}')

    if len(sys.argv) > 1:
        user_input = sys.argv[1]
    else:
        log('INFO', '请输入URL或漫画名:')
        log('INFO', '  整部下载: https://cn.dzmanga.com/comic/yirenzhixia-dongmantang')
        log('INFO', '  单话下载: https://cn.dzmanga.com/comic/chapter/yirenzhixia-dongmantang/0_800.html')
        log('INFO', '  搜索下载: 一人之下')
        user_input = input('>> ').strip()

    if not user_input:
        log('ERROR', '输入不能为空')
        return

    log('INFO', f'输入: {user_input}')

    if is_url(user_input):
        site = get_site_for_url(user_input)
        if not site:
            log('ERROR', f'暂不支持该网站: {user_input}')
            return

        log('INFO', f'使用适配器: {site.__class__.__name__}')
        url_type = site.detect_url_type(user_input)
        if url_type == 'catalog':
            log('INFO', 'URL类型: 目录页（整部下载）')
        elif url_type == 'chapter':
            log('INFO', 'URL类型: 章节页（单话下载）')

        result = site.download(user_input)
    else:
        log('INFO', f'搜索模式: "{user_input}"')
        search_results = search_all_sites(user_input)

        if not search_results:
            log('ERROR', f'在所有站点中均未找到 "{user_input}"')
            return

        site, result = search_results[0]

    log('INFO', '=' * 60)
    if result['success']:
        log('SUCCESS', f'下载成功: {result["title"]}')
        log('SUCCESS', f'输出路径: {result["output_path"]}')
        log('SUCCESS', f'内容数量: {result["page_count"]}')
        if result['file_size']:
            size_mb = result['file_size'] / 1024 / 1024
            log('SUCCESS', f'文件大小: {size_mb:.2f} MB')
    else:
        log('ERROR', f'下载失败: {result.get("message", "未知错误")}')
    log('INFO', '=' * 60)


if __name__ == '__main__':
    main()
