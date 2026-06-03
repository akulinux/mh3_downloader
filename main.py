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
    """在所有支持搜索的站点中搜索漫画，收集候选列表让用户选择"""
    from src.sites.dzmanga import DzMangaSite
    from src.sites.wujinhtbk import WuJinSite
    from src.sites.comic18 import Comic18Site

    # 收集所有候选
    candidates = []  # [(site, catalog_url, title, match_type, site_name)]
    for site_cls in [DzMangaSite, WuJinSite, Comic18Site]:
        try:
            site = site_cls()
            log('INFO', f'在 {site_cls.__name__} 中搜索 "{keyword}"...')
            site_candidates = site.search_candidates(keyword)
            for c in site_candidates:
                candidates.append((site, c['url'], c['title'], c['match_type'], site_cls.__name__))
        except Exception as e:
            log('WARNING', f'{site_cls.__name__} 搜索失败: {str(e)}')

    if not candidates:
        return None

    # 按匹配优先级排序: exact > all_words > starts_with > contains
    match_order = {'exact': 0, 'all_words': 1, 'starts_with': 2, 'contains': 3}
    candidates.sort(key=lambda c: match_order.get(c[3], 99))

    # 如果只有一个候选，直接返回
    if len(candidates) == 1:
        site, url, title, _, site_name = candidates[0]
        log('SUCCESS', f'找到: {title} ({site_name})')
        return site, url

    # 多个候选，让用户选择
    log('INFO', f'找到 {len(candidates)} 个匹配结果:')
    for i, (site, url, title, match_type, site_name) in enumerate(candidates, 1):
        match_label = {'exact': '精确匹配', 'all_words': '关键词全匹配', 'starts_with': '前缀匹配', 'contains': '模糊匹配'}.get(match_type, '')
        log('INFO', f'  [{i}] {title} ({site_name}, {match_label})')

    try:
        choice = input('请选择编号 (默认1): ').strip()
        idx = int(choice) if choice else 1
        if idx < 1 or idx > len(candidates):
            log('ERROR', f'无效选择: {idx}')
            return None
    except (ValueError, EOFError):
        idx = 1

    site, url, title, _, site_name = candidates[idx - 1]
    log('INFO', f'已选择: {title} ({site_name})')
    return site, url


def main():
    """主函数"""
    log('INFO', '=' * 60)
    log('INFO', '漫画下载器 v1.5')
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
        search_result = search_all_sites(user_input)

        if not search_result:
            log('ERROR', f'在所有站点中均未找到 "{user_input}"')
            return

        site, catalog_url = search_result
        result = site.download(catalog_url)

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
