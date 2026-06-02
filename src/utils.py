"""
工具函数模块 - 提供日志、请求头生成等辅助功能
"""

import os
import time
import random
from colorama import init, Fore, Style

# 初始化colorama
init(autoreset=True)

# 日志级别颜色
LOG_COLORS = {
    'DEBUG': Fore.CYAN,
    'INFO': Fore.GREEN,
    'WARNING': Fore.YELLOW,
    'ERROR': Fore.RED,
    'SUCCESS': Fore.MAGENTA,
}

def log(level, message):
    """彩色日志输出"""
    color = LOG_COLORS.get(level, Fore.WHITE)
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    safe_message = str(message).replace('\ufffd', '?')
    try:
        print(f"{color}[{timestamp}] [{level}] {safe_message}{Style.RESET_ALL}")
    except UnicodeEncodeError:
        safe_message = safe_message.encode('ascii', 'replace').decode('ascii')
        print(f"{color}[{timestamp}] [{level}] {safe_message}{Style.RESET_ALL}")

def get_headers(base_headers, **kwargs):
    """生成请求头，支持自定义参数"""
    headers = base_headers.copy()
    headers.update(kwargs)
    return headers

def random_delay(min_delay=1, max_delay=3):
    """随机延迟，避免请求过快"""
    delay = random.uniform(min_delay, max_delay)
    time.sleep(delay)

def sanitize_filename(filename):
    """清理文件名中的非法字符"""
    illegal_chars = ['<', '>', ':', '"', '/', '\\', '|', '?', '*']
    clean_name = filename
    for char in illegal_chars:
        clean_name = clean_name.replace(char, '_')
    return clean_name.strip()

def ensure_dir(directory):
    """确保目录存在"""
    if not os.path.exists(directory):
        os.makedirs(directory)
        log('DEBUG', f"创建目录: {directory}")

def format_file_size(size_bytes):
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"
