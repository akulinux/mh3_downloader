"""从18comic页面提取JS中的scramble逻辑"""
import os, sys, re
sys.path.insert(0, os.path.dirname(__file__))
from src.sites.comic18 import Comic18Site
from src.utils import log

AID = '1443962'
site = Comic18Site()

log('INFO', '初始化浏览器...')
if not site._ensure_session():
    log('ERROR', '会话建立失败')
    sys.exit(1)

log('INFO', f'获取页面: https://18comic.vip/photo/{AID}')
html = site._fetch_page(f'https://18comic.vip/photo/{AID}')
site._close_browser()

if not html:
    log('ERROR', '页面获取失败')
    sys.exit(1)

# 保存完整HTML供分析
with open('temp/debug_html.txt', 'w', encoding='utf-8') as f:
    f.write(html)
log('INFO', f'HTML saved to temp/debug_html.txt ({len(html)} chars)')

# 查找scramble相关JS变量和逻辑
patterns = [
    (r'scramble_id\s*=\s*(\d+)', 'scramble_id'),
    (r'var\s+scramble_id\s*=\s*(\d+)', 'scramble_id var'),
    (r'scramble', 'scramble keyword'),
    (r'md5', 'md5 reference'),
    (r'function\s+\w*scramble', 'scramble function'),
    (r'function\s+\w*decode', 'decode function'),
    (r'restore', 'restore function'),
    (r'num\s*=', 'num assignments'),
    (r'page_arr', 'page_arr'),
]

for pattern, desc in patterns:
    matches = list(re.finditer(pattern, html, re.IGNORECASE))
    if matches:
        log('INFO', f'--- {desc} ({len(matches)} matches) ---')
        for m in matches[:5]:
            start = max(0, m.start()-50)
            end = min(len(html), m.end()+100)
            snippet = html[start:end].replace('\n', ' ').replace('\r', '')
            log('DEBUG', f'  ...{snippet}...')

# 提取所有script标签内容
scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
log('INFO', f'\n找到 {len(scripts)} 个 script 块')
for i, s in enumerate(scripts):
    if 'scramble' in s.lower() or 'decode' in s.lower() or 'restore' in s.lower():
        log('INFO', f'\n=== Script #{i} (scramble/decode related, {len(s)} chars) ===')
        # Print in chunks
        for j in range(0, min(len(s), 3000), 500):
            chunk = s[j:j+500]
            log('DEBUG', chunk)
