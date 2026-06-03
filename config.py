"""
配置文件 - 漫画下载器
集中管理所有配置参数
"""

import os
import sys

# 项目根目录（兼容 PyInstaller 打包）
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 目录配置
TEMP_DIR = os.path.join(BASE_DIR, "temp")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

# 请求配置
REQUEST_TIMEOUT = 30
REQUEST_DELAY = 1

# 重试配置
MAX_RETRIES = 3
RETRY_DELAY = 2

# User-Agent列表
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

# 默认请求头（针对cn.dzmanga.com）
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

# PDF配置
PDF_DPI = 200
PDF_QUALITY = 95

# 18comic 浏览器捕获模式（绕过 descramble 公式逆向工程）
# True: 用浏览器加载页面等 JS 自动 descramble 后从 canvas 捕获正确图片
# False: 用 requests 下载原图 + Python descramble 公式
USE_BROWSER_CAPTURE_18COMIC = True
