"""深入分析18comic搜索结果HTML结构"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from bs4 import BeautifulSoup
import re

with open('temp_18comic_search.html', 'r', encoding='utf-8') as f:
    soup = BeautifulSoup(f.read(), 'html.parser')

# 找包含搜索结果的容器
print('=== RESULT CONTAINERS ===')
# 查找常见的结果列表容器
for sel in ['.list-thumb', '.comic-list', '.search-result', '.video-thumb',
            '.category-list', '.row', 'main', '#album_content',
            '.thumb-overlay', '.thumb-album', '.col-sm-6', '.col-xs-6']:
    items = soup.select(sel)
    if items and len(items) > 1:
        print(f'\n{sel}: {len(items)} items')
        # 看第一个的链接
        first = items[0]
        links = first.find_all('a', href=True)
        for a in links[:3]:
            print(f'  href={a["href"][:80]} text={a.get_text(strip=True)[:50]} title={a.get("title","")[:50]}')
        # 看img
        imgs = first.find_all('img')
        for img in imgs[:2]:
            print(f'  img alt={img.get("alt","")[:50]} src={img.get("src","")[:80]}')

# 直接查看所有album链接
print('\n=== ALL ALBUM LINKS (with context) ===')
for a in soup.find_all('a', href=re.compile(r'/album/\d+')):
    href = a['href']
    text = a.get_text(strip=True)
    title_attr = a.get('title', '')
    # 找父元素中的其他信息
    parent = a.parent
    parent_text = parent.get_text(strip=True)[:100] if parent else ''

    album_match = re.match(r'/album/(\d+)', href)
    album_id = album_match.group(1) if album_match else ''

    if album_id and not text:
        # 看img alt
        img = a.find('img')
        if img:
            text = img.get('alt', '') or img.get('title', '')
    if album_id:
        print(f'  id={album_id} href={href[:60]} text={text[:60]} title={title_attr[:60]}')
