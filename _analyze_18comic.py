"""分析18comic多章节和搜索结构"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from bs4 import BeautifulSoup
import re

with open('temp_18comic.html', 'r', encoding='utf-8') as f:
    html = f.read()
    soup = BeautifulSoup(html, 'html.parser')

# 找章节/系列信息
print('=== SERIES/EPISODE ===')
episode_div = soup.find('div', id='episodeblock')
if episode_div:
    links = episode_div.find_all('a', href=True)
    print(f'Episode links: {len(links)}')
    for a in links[:10]:
        print(f'  {a["href"][:100]} -> {a.get_text(strip=True)[:80]}')
else:
    # 找其他可能的章节区域
    for div_id in ['album_content', 'related_comics', 'episode']:
        div = soup.find('div', id=div_id)
        if div:
            print(f'\n#{div_id} found')
            links = div.find_all('a', href=True)
            for a in links[:5]:
                print(f'  {a["href"][:100]} -> {a.get_text(strip=True)[:50]}')

# 找"同系列"或"章节"
print('\n=== SERIES LINKS ===')
for a in soup.find_all('a', href=True):
    href = a['href']
    text = a.get_text(strip=True)
    if '/album/' in href or '/series/' in href:
        print(f'  {href[:100]} -> {text[:50]}')

# 搜索URL模式
print('\n=== SEARCH URL ===')
search_form = soup.find('form', action=re.compile(r'search'))
if search_form:
    print(f'Action: {search_form.get("action")}')
    inputs = search_form.find_all('input')
    for inp in inputs:
        print(f'  <input name={inp.get("name","")} type={inp.get("type","")}>')

# 找漫画信息标签
print('\n=== TAGS/INFO ===')
tag_divs = soup.find_all('div', class_=re.compile(r'tag|label|info|meta'))
for div in tag_divs[:10]:
    text = div.get_text(strip=True)
    if text and len(text) < 200:
        cls = div.get('class', [])
        print(f'  [{cls}] {text[:100].replace(chr(160), " ")}')

# 看页面顶部导航中的搜索
print('\n=== NAV SEARCH ===')
nav_links = soup.find_all('a', href=re.compile(r'search'))
for a in nav_links[:3]:
    print(f'  {a["href"][:100]}')

# 查看id=album_content内容
print('\n=== ALBUM CONTENT ===')
ac = soup.find('div', id='album_content')
if ac:
    # 找标题
    h1 = ac.find('h1')
    print(f'h1: {h1.get_text(strip=True) if h1 else "None"}')
    # 找分页信息
    page_info = ac.find('span', class_=re.compile(r'total|count|page'))
    if page_info:
        print(f'Page info: {page_info.get_text(strip=True)}')
