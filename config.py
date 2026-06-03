"""
配置文件 - 漫画下载器
集中管理所有配置参数，支持 option.yml 覆盖
"""

import os
import sys

# 项目根目录（兼容 PyInstaller 打包）
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---- 目录配置 ----
TEMP_DIR = os.path.join(BASE_DIR, "temp")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

# ---- 请求配置 ----
REQUEST_TIMEOUT = 30
REQUEST_DELAY = 1

# ---- 重试配置 ----
MAX_RETRIES = 3
RETRY_DELAY = 2

# ---- 下载配置 ----
DOWNLOAD_THREADS = 4          # 并发线程数
IMAGE_DELAY = 0.1             # 图片间延迟(秒)
SKIP_EXISTING = True          # 跳过已有PDF

# ---- 输出配置 ----
OUTPUT_FORMAT = "pdf"         # pdf | zip | both
KEEP_IMAGES = False           # 是否保留原始图片
IMAGE_FORMAT = "original"     # original | jpg | png | webp

# ---- PDF配置 ----
PDF_DPI = 200
PDF_QUALITY = 95

# ---- 18comic 专用 ----
CF_TIMEOUT = 60
BROWSER_VISIBLE = False          # 默认隐藏窗口（屏幕外，可免CF headless检测）
BROWSER_HEADLESS = False         # 无头模式: True=真正无头(可能被CF拦截), False=屏幕外模式
COOKIE_PERSIST = True            # 持久化 Cookie（备份，CF实际绑定浏览器指纹）
DESCRAMBLE_ENABLED = True

# ---- CDN 备用域名 ----
CDN_FALLBACK = True
_18COMIC_CDN_DOMAINS = [
    "https://cdn-msp3.18comic.vip",
    "https://cdn-msp2.18comic.vip",
    "https://cdn-msp1.18comic.vip",
    "https://cdn-msp4.18comic.vip",
    "https://cdn-msp5.18comic.vip",
]

# ---- User-Agent列表 ----
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

# ---- 默认请求头 ----
DEFAULT_HEADERS = {
    'User-Agent': USER_AGENTS[0],
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}

# 图片请求头
IMAGE_HEADERS = {
    'User-Agent': USER_AGENTS[0],
    'Accept': 'image/webp,image/apng,image/*,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Referer': 'https://www.twmanga.com/',
}

# 支持的图片格式
SUPPORTED_IMAGE_FORMATS = ['.jpg', '.jpeg', '.png', '.webp', '.gif']

# 18comic 浏览器捕获模式 —— 已废弃
USE_BROWSER_CAPTURE_18COMIC = False


# ============================================================
# 从 option.yml 加载覆盖（如果存在）
# ============================================================
def _load_option_yml():
    """从 option.yml 加载配置并覆盖默认值"""
    option_path = os.path.join(BASE_DIR, "option.yml")
    if not os.path.exists(option_path):
        return

    try:
        import yaml
    except ImportError:
        return  # pyyaml 未安装，忽略

    try:
        with open(option_path, 'r', encoding='utf-8') as f:
            cfg = yaml.safe_load(f)
        if not cfg or not isinstance(cfg, dict):
            return
    except Exception:
        return

    # 模块全局变量引用
    g = globals()

    # 目录配置
    dirs = cfg.get('directories', {}) or {}
    if dirs.get('temp_dir'):
        g['TEMP_DIR'] = os.path.join(BASE_DIR, dirs['temp_dir'].lstrip('./'))
    if dirs.get('output_dir'):
        g['OUTPUT_DIR'] = os.path.join(BASE_DIR, dirs['output_dir'].lstrip('./'))
    if dirs.get('logs_dir'):
        g['LOGS_DIR'] = os.path.join(BASE_DIR, dirs['logs_dir'].lstrip('./'))

    # 下载配置
    dl = cfg.get('download', {}) or {}
    g['DOWNLOAD_THREADS'] = dl.get('threads', g['DOWNLOAD_THREADS'])
    g['SKIP_EXISTING'] = dl.get('skip_existing', g['SKIP_EXISTING'])

    req = dl.get('request', {}) or {}
    g['REQUEST_TIMEOUT'] = req.get('timeout', g['REQUEST_TIMEOUT'])
    g['REQUEST_DELAY'] = req.get('delay', g['REQUEST_DELAY'])
    g['IMAGE_DELAY'] = req.get('image_delay', g['IMAGE_DELAY'])

    retry = dl.get('retry', {}) or {}
    g['MAX_RETRIES'] = retry.get('max_retries', g['MAX_RETRIES'])
    g['RETRY_DELAY'] = retry.get('delay', g['RETRY_DELAY'])

    g['CDN_FALLBACK'] = dl.get('cdn_fallback', g['CDN_FALLBACK'])

    # 输出配置
    out = cfg.get('output', {}) or {}
    g['OUTPUT_FORMAT'] = out.get('format', g['OUTPUT_FORMAT'])
    g['KEEP_IMAGES'] = out.get('keep_images', g['KEEP_IMAGES'])
    g['IMAGE_FORMAT'] = out.get('image_format', g['IMAGE_FORMAT'])

    pdf = out.get('pdf', {}) or {}
    g['PDF_DPI'] = pdf.get('dpi', g['PDF_DPI'])
    g['PDF_QUALITY'] = pdf.get('quality', g['PDF_QUALITY'])

    # 18comic 专用
    c18 = cfg.get('comic18', {}) or {}
    g['CF_TIMEOUT'] = c18.get('cf_timeout', g['CF_TIMEOUT'])
    g['BROWSER_VISIBLE'] = c18.get('browser_visible', g['BROWSER_VISIBLE'])
    g['BROWSER_HEADLESS'] = c18.get('browser_headless', g['BROWSER_HEADLESS'])
    g['COOKIE_PERSIST'] = c18.get('cookie_persist', g['COOKIE_PERSIST'])
    g['DESCRAMBLE_ENABLED'] = c18.get('descramble', g['DESCRAMBLE_ENABLED'])

    # 日志配置
    log_cfg = cfg.get('logging', {}) or {}
    if log_cfg.get('level'):
        g['LOG_LEVEL'] = log_cfg['level']


_load_option_yml()
