"""
下载并解码 jquery.photo-0.6.js 中的 obfuscated descramble 逻辑
"""
import requests, re, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from src.sites.comic18 import Comic18Site

# 通过session下载JS文件（需要代理+cookies）
site = Comic18Site()
if not site._ensure_session():
    print('ERROR: 无法建立会话')
    sys.exit(1)

# 下载 jquery.photo-0.6.js
url = 'https://18comic.vip/templates/frontend/airav/js/jquery.photo-0.6.js'
resp = site.session.get(url)
if resp.status_code != 200:
    print(f'ERROR: HTTP {resp.status_code}')
    sys.exit(1)

js_code = resp.text
print(f'Downloaded: {len(js_code)} chars')
site._close_browser()

# 保存原始文件
with open('temp/photo-0.6.js', 'w', encoding='utf-8') as f:
    f.write(js_code)

# 查找 eval(function(p,a,c,k,e,d){...}) 模式
eval_match = re.search(r'eval\(function\(([^)]*)\)\s*\{([^}]*return[^}]*)\}\((.*?)\)\)', js_code, re.DOTALL)
if not eval_match:
    # Try simpler pattern
    eval_match = re.search(r'eval\(function\(.*?\)\{.*?\}\((.*?)\)\)', js_code, re.DOTALL)

if eval_match:
    print(f'Found eval wrapper: {eval_match.group(0)[:200]}')
else:
    print('No eval wrapper found in expected format')
    # Print the end of the JS file where eval should be
    print('Last 2000 chars:')
    print(js_code[-2000:])

# 查找关键变量
print('\n--- Looking for get_num logic ---')
for m in re.finditer(r'get_num', js_code):
    start = max(0, m.start()-100)
    end = min(len(js_code), m.end()+100)
    print(js_code[start:end])

# The string array
array_match = re.search(r'var\s+_0x28dfc1\s*=\s*\[(.*?)\];', js_code, re.DOTALL)
if array_match:
    arr_str = array_match.group(1)
    items = re.findall(r"'([^']*)'", arr_str)
    print(f'\n--- String array ({len(items)} items) ---')
    for i, item in enumerate(items):
        if '|' in item and len(item) > 50:
            parts = item.split('|')
            print(f'  [{i}] pipe-separated ({len(parts)} parts):')
            for j, p in enumerate(parts):
                print(f'    [{j}] = {p}')
        else:
            print(f'  [{i}] = {item}')
