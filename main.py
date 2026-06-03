#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
漫画下载器 - 统一入口
根据URL自动识别网站类型，路由到对应适配器

用法:
  python main.py <URL_or_keyword>          # 下载
  python main.py <URL> -o ./downloads       # 指定输出目录
  python main.py <URL> -f zip               # 输出ZIP格式
  python main.py <URL> -t 8                 # 8线程下载
  python main.py <URL> -c option.yml        # 指定配置文件
  python main.py --list                     # 列出支持的站点
"""

import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.join(sys._MEIPASS, '.'))

if sys.platform == 'win32':
    os.system('')
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

from src.utils import log
from src.sites.base import get_site_for_url, list_supported_sites
import config


def is_url(text):
    return text.startswith('http://') or text.startswith('https://')


def search_all_sites(keyword):
    from src.sites.dzmanga import DzMangaSite
    from src.sites.wujinhtbk import WuJinSite
    from src.sites.comic18 import Comic18Site

    candidates = []
    for site_cls in [DzMangaSite, WuJinSite, Comic18Site]:
        try:
            site = site_cls()
            log('INFO', f'在 {site_cls.__name__} 中搜索 "{keyword}"...')
            site_candidates = site.search_candidates(keyword)
            for c in site_candidates:
                candidates.append(
                    (site, c['url'], c['title'], c['match_type'], site_cls.__name__)
                )
        except Exception as e:
            log('WARNING', f'{site_cls.__name__} 搜索失败: {str(e)}')

    if not candidates:
        return None

    match_order = {'exact': 0, 'all_words': 1, 'starts_with': 2, 'contains': 3}
    candidates.sort(key=lambda c: match_order.get(c[3], 99))

    if len(candidates) == 1:
        site, url, title, _, site_name = candidates[0]
        log('SUCCESS', f'找到: {title} ({site_name})')
        return site, url

    log('INFO', f'找到 {len(candidates)} 个匹配结果:')
    for i, (site, url, title, match_type, site_name) in enumerate(candidates, 1):
        match_label = {
            'exact': '精确匹配', 'all_words': '关键词全匹配',
            'starts_with': '前缀匹配', 'contains': '模糊匹配'
        }.get(match_type, '')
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


def print_banner():
    log('INFO', '=' * 60)
    log('INFO', '漫画下载器 v4.13')
    log('INFO', '=' * 60)
    sites = list_supported_sites()
    log('INFO', f'已支持 {len(sites)} 个网站:')
    for name, keywords in sites:
        log('INFO', f'  - {name}: {", ".join(keywords)}')


def build_parser():
    parser = argparse.ArgumentParser(
        description='漫画下载器 - 支持多站点自动识别',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py https://18comic.vip/photo/1443509
  python main.py https://18comic.vip/album/123456 -f zip -t 8
  python main.py "一人之下"
  python main.py https://18comic.vip/photo/1443509 -o ./my_comics -f both --keep
        """,
    )
    parser.add_argument('target', nargs='?', help='URL 或搜索关键词')
    parser.add_argument('-o', '--output-dir', default=None,
                        help='输出目录 (默认: ./output)')
    parser.add_argument('-c', '--config', default=None,
                        help='配置文件路径 (默认: option.yml)')
    parser.add_argument('-f', '--format', choices=['pdf', 'zip', 'both'],
                        default=None, help='输出格式 (默认: pdf)')
    parser.add_argument('-t', '--threads', type=int, default=None,
                        help=f'下载线程数 (默认: {config.DOWNLOAD_THREADS})')
    parser.add_argument('--keep', action='store_true',
                        help='保留原始图片文件（不删除临时目录）')
    parser.add_argument('--img-format', choices=['original', 'jpg', 'png', 'webp'],
                        default=None, help='图片格式转换 (默认: original)')
    parser.add_argument('--no-descramble', action='store_true',
                        help='禁用反扰乱（18comic）')
    parser.add_argument('--no-cdn-fallback', action='store_true',
                        help='禁用CDN域名自动切换')
    parser.add_argument('--headless', action='store_true',
                        help='无头模式（不弹出浏览器窗口）')
    parser.add_argument('--no-cookie-persist', action='store_true',
                        help='禁用Cookie持久化（每次都重新打开浏览器）')
    parser.add_argument('--list', action='store_true',
                        help='列出所有支持的网站后退出')
    return parser


def apply_args(args):
    """将命令行参数应用到 config 模块"""
    if args.format:
        config.OUTPUT_FORMAT = args.format
    if args.keep:
        config.KEEP_IMAGES = True
    if args.threads is not None:
        config.DOWNLOAD_THREADS = args.threads
    if args.img_format:
        config.IMAGE_FORMAT = args.img_format
    if args.no_descramble:
        config.DESCRAMBLE_ENABLED = False
    if args.no_cdn_fallback:
        config.CDN_FALLBACK = False
    if args.headless:
        config.BROWSER_VISIBLE = False
        config.BROWSER_HEADLESS = True
    if args.no_cookie_persist:
        config.COOKIE_PERSIST = False


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.list:
        print_banner()
        return

    print_banner()

    if not args.target:
        log('INFO', '请输入URL或搜索关键词:')
        log('INFO', '  单话: https://18comic.vip/photo/1443509')
        log('INFO', '  整部: https://18comic.vip/album/123456')
        log('INFO', '  搜索: 一人之下')
        log('INFO', '  帮助: python main.py -h')
        args.target = input('>> ').strip()

    if not args.target:
        log('ERROR', '输入不能为空')
        return

    apply_args(args)
    output_dir = args.output_dir or config.OUTPUT_DIR

    log('INFO', f'输出目录: {output_dir}')
    log('INFO', f'输出格式: {config.OUTPUT_FORMAT}')
    log('INFO', f'并发线程: {config.DOWNLOAD_THREADS}')
    if config.KEEP_IMAGES:
        log('INFO', '保留原始图片: 是')
    if config.IMAGE_FORMAT != 'original':
        log('INFO', f'图片格式转换: {config.IMAGE_FORMAT}')

    log('INFO', f'输入: {args.target}')

    if is_url(args.target):
        site = get_site_for_url(args.target)
        if not site:
            log('ERROR', f'暂不支持该网站: {args.target}')
            return

        log('INFO', f'使用适配器: {site.__class__.__name__}')
        url_type = site.detect_url_type(args.target)
        if url_type == 'catalog':
            log('INFO', 'URL类型: 目录页（整部下载）')
        elif url_type == 'chapter':
            log('INFO', 'URL类型: 章节页（单话下载）')

        result = site.download(args.target, output_dir)
    else:
        log('INFO', f'搜索模式: "{args.target}"')
        search_result = search_all_sites(args.target)
        if not search_result:
            log('ERROR', f'在所有站点中均未找到 "{args.target}"')
            return
        site, catalog_url = search_result
        result = site.download(catalog_url, output_dir)

    log('INFO', '=' * 60)
    if result['success']:
        log('SUCCESS', f'下载成功: {result["title"]}')
        log('SUCCESS', f'输出路径: {result["output_path"]}')
        if result['page_count']:
            log('SUCCESS', f'内容数量: {result["page_count"]}')
        if result['file_size']:
            size_mb = result['file_size'] / 1024 / 1024
            log('SUCCESS', f'文件大小: {size_mb:.2f} MB')
    else:
        log('ERROR', f'下载失败: {result.get("message", "未知错误")}')
    log('INFO', '=' * 60)


if __name__ == '__main__':
    main()
