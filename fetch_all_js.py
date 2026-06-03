"""Fetch all related JS files and inline scripts"""
import requests

PROXY = 'socks5://127.0.0.1:7890'
s = requests.Session()
s.proxies = {'http': PROXY, 'https': PROXY}

BASE = 'https://18comic.vip'

# JS files to fetch
files = [
    '/templates/frontend/airav/js/jquery.photo-0.3.js',
    '/templates/frontend/airav/js/jquery.photo-0.4.js',
    '/templates/frontend/airav/js/md5.min.js',
]

for f in files:
    url = BASE + f
    print(f'Fetching {url}...')
    try:
        resp = s.get(url, timeout=30, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://18comic.vip/photo/1443962',
        })
        if resp.status_code == 200:
            local_name = f.split('/')[-1]
            with open(f'temp/{local_name}', 'w', encoding='utf-8') as fh:
                fh.write(resp.text)
            print(f'  -> temp/{local_name} ({len(resp.text)} bytes)')
            
            # Search for get_num
            if 'get_num' in resp.text:
                import re
                for m in re.finditer(r'.{0,100}get_num.{0,300}', resp.text):
                    print(f'  GET_NUM: {m.group()[:300]}')
        else:
            print(f'  Failed: {resp.status_code}')
    except Exception as e:
        print(f'  Error: {e}')

# Also extract the full inline script 65
html = open('temp/debug_html.txt', 'r', encoding='utf-8').read()
import re
inlines = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
# Get script 65 (0-indexed)
script65 = ''
for i, s in enumerate(inlines):
    if s.strip():
        if i == 64:  # 0-indexed, 65th non-empty?
            script65 = s
            print(f'\nInline script #{i}: {len(s)} chars')
            with open('temp/inline_photo_script.js', 'w', encoding='utf-8') as fh:
                fh.write(s)
            break

# Check for get_num in all inline scripts
for i, s in enumerate(inlines):
    if 'get_num' in s:
        print(f'\n=== get_num found in inline {i} ===')
        idx = s.index('get_num')
        print(s[max(0,idx-50):idx+200])

print('\nDone!')
