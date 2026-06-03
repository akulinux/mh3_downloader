"""获取并分析18comic album页面（系列/多话）"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from DrissionPage import ChromiumPage, ChromiumOptions
from bs4 import BeautifulSoup
import re, time

co = ChromiumOptions()
co.set_argument('--proxy-server=socks5://127.0.0.1:7890')
co.headless(False)

page = ChromiumPage(co)

try:
    # 访问album页面（秘密教学系列）
    url = 'https://18comic.vip/album/1114751'
    print(f"Getting {url}...")
    page.get(url)

    for i in range(15):
        time.sleep(2)
        title = page.title
        if 'Just a moment' not in title and '请稍候' not in title:
            break
    print(f"Title: {title}")

    html = page.html
    with open('temp_18comic_album.html', 'w', encoding='utf-8') as f:
        f.write(html)
    print("Album HTML saved")

    soup = BeautifulSoup(html, 'html.parser')

    # 找系列中的章节
    print('\n=== EPISODES ===')
    episode_div = soup.find('div', id='episodeblock')
    if episode_div:
        links = episode_div.find_all('a', href=True)
        print(f'Episode links: {len(links)}')
        for a in links[:10]:
            print(f'  {a["href"][:80]} -> {a.get_text(strip=True)[:50]}')

    # 找所有photo链接
    print('\n=== PHOTO LINKS ===')
    photo_links = soup.find_all('a', href=re.compile(r'/photo/\d+'))
    seen = set()
    for a in photo_links:
        href = a['href']
        match = re.match(r'/photo/(\d+)', href)
        if match:
            pid = match.group(1)
            if pid not in seen:
                seen.add(pid)
                text = a.get_text(strip=True)
                title_attr = a.get('title', '')
                print(f'  /photo/{pid} text={text[:40]} title={title_attr[:40]}')
    print(f'Total unique photo IDs: {len(seen)}')

    # 找标题
    h1 = soup.find('h1')
    print(f'\nH1: {h1.get_text(strip=True)[:80] if h1 else "None"}')

finally:
    page.quit()
