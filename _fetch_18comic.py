"""用DrissionPage获取18comic页面 - 非headless过CF验证"""
from DrissionPage import ChromiumPage, ChromiumOptions
import time

co = ChromiumOptions()
co.set_argument('--proxy-server=socks5://127.0.0.1:7890')
# 不用headless，CF会检测
co.headless(False)

page = ChromiumPage(co)

try:
    print("Navigating to 18comic...")
    page.get('https://18comic.vip/photo/1443962')

    # 等待Cloudflare挑战完成，最多等60秒
    for i in range(30):
        time.sleep(2)
        title = page.title
        print(f"[{i*2}s] Title: {title}")
        if 'Just a moment' not in title and '请稍候' not in title and 'challenge' not in title.lower():
            break

    html = page.html
    title = page.title
    print(f"\nFinal title: {title}")
    print(f"HTML length: {len(html)}")

    with open('temp_18comic.html', 'w', encoding='utf-8') as f:
        f.write(html)
    print("HTML saved to temp_18comic.html")

    # Print cookies
    cookies = page.cookies()
    print(f"\nCookies ({len(cookies)}):")
    for c in cookies:
        name = c.get('name', '')
        value = str(c.get('value', ''))[:60]
        print(f"  {name}={value}")

finally:
    page.quit()
