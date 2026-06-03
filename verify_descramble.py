"""
终极验证：浏览器 canvas 捕获 vs Python descramble 对比测试

使用 DrissionPage 打开章节页面，捕获 canvas（网站 JS 渲染的正确版本），
同时用 requests 下载原始图片并用 descramble.py 处理，逐像素对比。
"""
import base64
import hashlib
import io
import os
import sys
import time

# Add src to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

AID = 1443962
CDN = 'https://cdn-msp2.18comic.vip'
CHAPTER_URL = f'https://18comic.vip/photo/{AID}'

def main():
    from DrissionPage import ChromiumPage, ChromiumOptions
    
    # Setup browser
    co = ChromiumOptions()
    co.headless(False)
    # Auto-detect proxy
    import socket
    proxy = None
    for port in [7890, 1080, 10809]:
        try:
            s = socket.socket()
            s.settimeout(0.5)
            s.connect(('127.0.0.1', port))
            s.close()
            proxy = f'http://127.0.0.1:{port}'
            print(f'检测到代理: {proxy}')
            break
        except:
            pass
    
    if proxy:
        co.set_argument(f'--proxy-server={proxy}')
    
    print('启动浏览器...')
    page = ChromiumPage(co)
    
    # Navigate to home page for CF
    page.get('https://18comic.vip/')
    print('等待 Cloudflare 验证...')
    for i in range(30):
        time.sleep(2)
        title = page.title.lower()
        if 'just a moment' not in title and '请稍候' not in title:
            print(f'CF通过 (title: {title[:50]})')
            break
    else:
        print('CF验证超时！')
        page.quit()
        return
    
    # Navigate to chapter
    print(f'导航到章节: {CHAPTER_URL}')
    page.get(CHAPTER_URL)
    time.sleep(5)
    
    # Wait for descramble to complete
    print('等待图片 descramble...')
    for i in range(20):
        time.sleep(1)
        js = """
        var canvases = document.querySelectorAll('canvas');
        var ready = 0;
        for (var i = 0; i < canvases.length; i++) {
            if (canvases[i].width > 0 && canvases[i].height > 0) ready++;
        }
        return ready + '/' + canvases.length;
        """
        result = page.run_js(js)
        print(f'  Canvas 状态: {result}')
        if '/' in str(result):
            ready, total = result.split('/')
            if int(ready) >= min(int(total), 5):  # At least 5 or all
                break
    
    # Capture first 5 canvases
    os.makedirs('temp/verify_test', exist_ok=True)
    
    print('\n=== 开始对比测试 ===')
    
    for img_idx in range(5):
        idx_str = f'{img_idx+1:05d}'
        
        # 1. Capture canvas from browser
        js = f"""
        var imgs = document.querySelectorAll('img[id*="album_photo"]');
        if (imgs.length > {img_idx}) {{
            var img = imgs[{img_idx}];
            var canvas = img.nextElementSibling;
            if (canvas && canvas.tagName === 'CANVAS' && canvas.width > 0) {{
                return canvas.toDataURL('image/webp', 0.95);
            }}
        }}
        return null;
        """
        canvas_b64 = page.run_js(js)
        
        if canvas_b64 and canvas_b64.startswith('data:'):
            b64_data = canvas_b64.split(',', 1)[1]
            canvas_bytes = base64.b64decode(b64_data)
            canvas_path = f'temp/verify_test/{idx_str}_canvas.webp'
            with open(canvas_path, 'wb') as f:
                f.write(canvas_bytes)
            print(f'\n[{idx_str}] Canvas 捕获: {len(canvas_bytes)} bytes -> {canvas_path}')
        else:
            canvas_bytes = None
            print(f'\n[{idx_str}] Canvas 捕获失败!')
            continue
        
        # 2. Download scrambled image via requests
        import requests
        img_url = f'{CDN}/media/photos/{AID}/{idx_str}.webp'
        
        if proxy:
            proxies = {'http': proxy, 'https': proxy}
        else:
            proxies = None
        
        cookies = page.cookies()
        cookie_dict = {c.get('name', ''): c.get('value', '') for c in cookies if c.get('name')}
        
        session = requests.Session()
        session.proxies = proxies
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': CHAPTER_URL,
            'Accept': 'image/webp,image/*,*/*;q=0.8',
        })
        for k, v in cookie_dict.items():
            session.cookies.set(k, v, domain='18comic.vip')
        
        resp = session.get(img_url, timeout=30)
        if resp.status_code == 200 and len(resp.content) > 2000:
            scrambled_bytes = resp.content
            scrambled_path = f'temp/verify_test/{idx_str}_scrambled.webp'
            with open(scrambled_path, 'wb') as f:
                f.write(scrambled_bytes)
            print(f'[{idx_str}] 下载乱序图: {len(scrambled_bytes)} bytes')
        else:
            print(f'[{idx_str}] 下载失败: HTTP {resp.status_code}')
            continue
        
        # 3. Descramble in Python
        from src.descramble import descramble_image, get_segment_count
        filename = f'{idx_str}.webp'
        n = get_segment_count(AID, filename)
        print(f'[{idx_str}] N={n} (md5 last=...{hashlib.md5((str(AID)+idx_str).encode()).hexdigest()[-1]})')
        
        try:
            descrambled_bytes = descramble_image(scrambled_bytes, AID, filename)
            descrambled_path = f'temp/verify_test/{idx_str}_python.webp'
            with open(descrambled_path, 'wb') as f:
                f.write(descrambled_bytes)
            print(f'[{idx_str}] Python descramble: {len(descrambled_bytes)} bytes')
        except Exception as e:
            print(f'[{idx_str}] Python descramble 失败: {e}')
            continue
        
        # 4. Compare
        from PIL import Image
        canvas_img = Image.open(io.BytesIO(canvas_bytes))
        python_img = Image.open(io.BytesIO(descrambled_bytes))
        
        print(f'[{idx_str}] Canvas 尺寸: {canvas_img.size}')
        print(f'[{idx_str}] Python 尺寸: {python_img.size}')
        
        if canvas_img.size == python_img.size:
            # Check pixel difference
            import numpy as np
            c_arr = np.array(canvas_img)
            p_arr = np.array(python_img)
            if c_arr.shape == p_arr.shape:
                diff = np.abs(c_arr.astype(int) - p_arr.astype(int))
                max_diff = diff.max()
                mean_diff = diff.mean()
                identical = (diff == 0).all()
                print(f'[{idx_str}] 像素对比: max_diff={max_diff}, mean_diff={mean_diff:.2f}, identical={identical}')
                if identical:
                    print(f'[{idx_str}] ✅ 完全一致！')
                elif mean_diff < 5:
                    print(f'[{idx_str}] ⚠️ 轻微差异（可能是WebP压缩）')
                else:
                    print(f'[{idx_str}] ❌ 明显差异！')
            else:
                print(f'[{idx_str}] ❌ 数组形状不同: {c_arr.shape} vs {p_arr.shape}')
        else:
            print(f'[{idx_str}] ❌ 尺寸不匹配!')
    
    print('\n=== 测试完成 ===')
    print('对比结果保存在 temp/verify_test/')
    page.quit()

if __name__ == '__main__':
    main()
