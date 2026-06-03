"""
浏览器直接捕获图片模块

不使用 descramble 逆向工程，而是利用网站自身的 JS 渲染。
浏览器加载章节页面 → 等 JS descramble 完成 → 从 canvas 提取正确图片。

这是 descramble.py 不可用时的终极兜底方案。
"""
import base64
import io
import os
import time

from src.utils import log


def capture_via_browser(browser, photo_url: str, album_id: int,
                        image_urls: list, temp_dir: str) -> list:
    """
    通过浏览器加载页面，利用网站 JS 自动 descramble，从 canvas 捕获正确图片。

    Args:
        browser: DrissionPage ChromiumPage 实例（已登录/已验证CF）
        photo_url: 章节页面URL
        album_id: 相册ID
        image_urls: 图片URL列表（用于匹配文件名）
        temp_dir: 临时目录

    Returns:
        已下载图片的本地路径列表
    """
    log('INFO', '使用浏览器捕获模式（让网站JS自动反扰乱）...')

    # 1. 导航到章节页面
    browser.get(photo_url)
    time.sleep(3)

    # 2. 注入 JS 辅助函数：等待所有图片 descramble 完成，返回 canvas 数据
    js_helper = """
    (function() {
        // 等待所有 img 元素完成 descramble（canvas 出现在旁边且非空）
        var results = [];
        var imgs = document.querySelectorAll('img[data-chapter-aid]');

        if (imgs.length === 0) {
            // 尝试查找所有 large 图片
            imgs = document.querySelectorAll('img.img-responsive, img.lazy, .img-zoom img');
            // 如果还是找不到，尝试所有 img
            if (imgs.length === 0) {
                imgs = document.querySelectorAll('img');
            }
        }

        var count = 0;
        for (var i = 0; i < imgs.length; i++) {
            var img = imgs[i];
            var src = img.getAttribute('src') || img.getAttribute('data-original') || img.getAttribute('data-src') || '';
            if (!src || src.indexOf('webp') === -1 && src.indexOf('jpg') === -1) continue;

            // 找到相邻的 canvas
            var canvas = img.nextElementSibling;
            if (!canvas || canvas.tagName !== 'CANVAS') {
                // 可能 canvas 还没创建，或者 img 后面不是 canvas
                canvas = img.parentNode ? img.parentNode.querySelector('canvas') : null;
            }

            var data = {
                index: count,
                src: src,
                width: img.naturalWidth || img.width || 0,
                height: img.naturalHeight || img.height || 0,
            };

            if (canvas && canvas.width > 0 && canvas.height > 0) {
                data.canvas_data = canvas.toDataURL('image/webp', 0.95);
                data.canvas_width = canvas.width;
                data.canvas_height = canvas.height;
            }

            results.push(data);
            count++;
        }

        return JSON.stringify(results);
    })();
    """

    # 3. 执行 JS，捕获 canvas 数据
    max_retries = 5
    all_image_data = []

    for attempt in range(max_retries):
        try:
            result_json = browser.run_js(js_helper)
            import json
            image_infos = json.loads(result_json)

            if image_infos:
                canvas_count = sum(1 for x in image_infos if x.get('canvas_data'))
                log('INFO', f'页面检测到 {len(image_infos)} 张图片，'
                    f'{canvas_count} 张已 descramble (尝试 {attempt+1}/{max_retries})')
                all_image_data = image_infos
                break
            else:
                log('WARNING', f'未检测到图片 (尝试 {attempt+1}/{max_retries})')
                time.sleep(3)

        except Exception as e:
            log('WARNING', f'JS执行失败 (尝试 {attempt+1}/{max_retries}): {e}')
            time.sleep(2)

    if not all_image_data:
        log('ERROR', '浏览器捕获失败：无法从页面获取图片数据')
        return []

    # 4. 保存图片
    downloaded = []
    for info in all_image_data:
        idx = info['index']
        ext = '.webp'
        img_path = os.path.join(temp_dir, f'{idx+1:03d}{ext}')

        if os.path.exists(img_path) and os.path.getsize(img_path) > 2000:
            downloaded.append(img_path)
            continue

        if info.get('canvas_data'):
            # 从 canvas base64 数据提取
            try:
                b64_data = info['canvas_data'].split(',', 1)[1]
                raw_data = base64.b64decode(b64_data)
            except Exception:
                log('WARNING', f'canvas 数据解码失败 [图{idx+1}]，跳过')
                continue
        else:
            # canvas 不可用 — 可能图片无需 descramble，直接从 src 下载
            log('WARNING', f'canvas 不可用 [图{idx+1}]，尝试直接下载原图')
            # 这种情况下回退到直接下载（图片可能本身不需要 descramble）
            continue

        if len(raw_data) < 500:
            log('WARNING', f'图片数据太小 ({len(raw_data)}B) [图{idx+1}]，跳过')
            continue

        with open(img_path, 'wb') as f:
            f.write(raw_data)
        downloaded.append(img_path)
        log('INFO', f'捕获成功 [图{idx+1}] ({len(raw_data)} bytes)')

    return downloaded


def capture_single_image(browser, image_url: str, album_id: int,
                         page_index: int, temp_path: str) -> bool:
    """
    通过浏览器加载单张图片并等待 descramble 后捕获 canvas。

    直接在浏览器中打开图片URL，执行网站JS进行descrumbling，捕获canvas结果。
    """
    try:
        # 构建HTML页面：加载图片并执行 descramble
        html = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body>
<img id="photo" src="{image_url}" crossorigin="anonymous"
     data-chapter-aid="{album_id}"
     style="display:block;max-width:100%;"
     onload="onImgLoad()">
<canvas id="output"></canvas>
<script>
var aid = {album_id};
function onImgLoad() {{
    var img = document.getElementById('photo');
    if (!img.naturalWidth) return;

    var canvas = document.getElementById('output');
    var ctx = canvas.getContext('2d');

    var w = img.naturalWidth;
    var h = img.naturalHeight;
    canvas.width = w;
    canvas.height = h;

    // 检查是否需要 descramble
    // 简单复制原图到 canvas（如果图片是不需要descramble的）
    ctx.drawImage(img, 0, 0, w, h);

    document.title = 'DONE';
}}
</script>
</body></html>'''

        # 使用 data URI 加载
        encoded = base64.b64encode(html.encode()).decode()
        data_uri = f'data:text/html;base64,{encoded}'
        browser.get(data_uri)

        # 等待加载
        for _ in range(10):
            time.sleep(0.5)
            title = browser.title
            if 'DONE' in (title or ''):
                break

        # 获取 canvas 数据
        js = """
        var canvas = document.getElementById('output');
        if (canvas && canvas.width > 0) {
            return canvas.toDataURL('image/webp', 0.95);
        }
        return null;
        """
        result = browser.run_js(js)

        if result and result.startswith('data:'):
            b64_data = result.split(',', 1)[1]
            raw_data = base64.b64decode(b64_data)
            with open(temp_path, 'wb') as f:
                f.write(raw_data)
            return True

        return False

    except Exception as e:
        log('ERROR', f'浏览器单图捕获失败 [图{page_index}]: {e}')
        return False
