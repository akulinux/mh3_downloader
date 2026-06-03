"""测试18comic图片下载"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from DrissionPage import ChromiumPage, ChromiumOptions
import time

co = ChromiumOptions()
co.set_argument('--proxy-server=socks5://127.0.0.1:7890')
co.headless(False)

page = ChromiumPage(co)

try:
    # 先访问详情页获取cookies
    print("Step 1: Get page + cookies...")
    page.get('https://18comic.vip/photo/1443962')
    time.sleep(5)

    # 获取cookies
    cookies = page.cookies()
    cookie_dict = {}
    for c in cookies:
        cookie_dict[c.get('name', '')] = c.get('value', '')

    print(f"Got {len(cookie_dict)} cookies")
    print(f"cf_clearance: {cookie_dict.get('cf_clearance', 'N/A')[:30]}")

    # 测试直接下载图片
    print("\nStep 2: Download test image...")
    import requests
    s = requests.Session()
    s.proxies = {'http': 'socks5://127.0.0.1:7890', 'https': 'socks5://127.0.0.1:7890'}

    # 设置cookie
    for name, value in cookie_dict.items():
        s.cookies.set(name, value, domain='18comic.vip')

    img_url = 'https://cdn-msp3.18comic.vip/media/photos/1443962/00001.webp'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://18comic.vip/photo/1443962',
        'Accept': 'image/webp,image/*,*/*;q=0.8',
    }
    resp = s.get(img_url, headers=headers, timeout=15)
    print(f"Image status: {resp.status_code}, size: {len(resp.content)} bytes")
    if resp.status_code == 200 and len(resp.content) > 1000:
        with open('temp_test_img.webp', 'wb') as f:
            f.write(resp.content)
        print("Image saved to temp_test_img.webp")
    else:
        print(f"Failed: {resp.text[:200]}")

    # 测试搜索
    print("\nStep 3: Test search...")
    search_url = 'https://18comic.vip/search/photos?search_query=秘密教学&main_tag=0'
    page.get(search_url)
    time.sleep(5)
    title = page.title
    print(f"Search page title: {title}")

    # 保存搜索页
    with open('temp_18comic_search.html', 'w', encoding='utf-8') as f:
        f.write(page.html)
    print("Search HTML saved")

finally:
    page.quit()
