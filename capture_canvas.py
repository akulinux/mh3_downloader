"""
在浏览器中执行descramble JS逻辑，获取正确的渲染图片和参数
"""
import os, sys, time, io, base64
sys.path.insert(0, os.path.dirname(__file__))

from PIL import Image
from src.sites.comic18 import Comic18Site
from src.utils import log, ensure_dir

AID = '1443962'
OUT_DIR = 'temp/browser_render'
ensure_dir(OUT_DIR)

site = Comic18Site()
log('INFO', '初始化浏览器...')
if not site._ensure_session():
    log('ERROR', '会话建立失败')
    sys.exit(1)

page = site._browser
page.get(f'https://18comic.vip/photo/{AID}')

# 等待CF验证 + JS加载
for i in range(30):
    time.sleep(1)
    if site._cf_passed(page):
        log('INFO', 'CF验证通过')
        break

# 等待页面完全加载（特别是JS文件）
time.sleep(5)

# 尝试找到并执行 get_num 函数来获取N值
log('INFO', '--- 测试 get_num 函数 ---')
test_js = '''
(function() {
    var results = [];
    // 尝试不同的变量名
    var funcs = ['get_num', 'scramble_image_for_new', 'scrambleProcessed'];
    for (var i = 0; i < funcs.length; i++) {
        try {
            var f = eval(funcs[i]);
            results.push(funcs[i] + ': ' + typeof f);
        } catch(e) {
            results.push(funcs[i] + ': NOT FOUND');
        }
    }
    
    // 查找 window 上的函数
    var winFuncs = [];
    for (var key in window) {
        if (key.toLowerCase().indexOf('scramble') >= 0 || key.toLowerCase().indexOf('get_num') >= 0) {
            winFuncs.push(key + ': ' + typeof window[key]);
        }
    }
    
    return JSON.stringify({results: results, winFuncs: winFuncs});
})();
'''

result = page.run_js(test_js)
log('INFO', f'Function search: {result}')

# 搜索全局作用域中的相关函数
test_js2 = '''
(function() {
    var names = [];
    // Search all global variables
    for (var key in window) {
        if (typeof window[key] === 'function' && 
            (key.indexOf('scramble') >= 0 || key.indexOf('num') >= 0 ||
             key.indexOf('photo') >= 0 || key.indexOf('image') >= 0)) {
            names.push(key);
        }
    }
    return JSON.stringify(names.slice(0, 30));
})();
'''

result2 = page.run_js(test_js2)
log('INFO', f'Related global functions: {result2}')

# 等待scramble完成
log('INFO', '等待图片descramble...')
time.sleep(8)

# 截取每个scramble-page div
page.set.window.size(1000, 1300)
time.sleep(1)

for idx in range(1, 19):
    div_id = f'{idx:05d}.webp'
    try:
        div = page.ele(f'css:div#{div_id}', timeout=5)
        if not div:
            log('WARNING', f'[{idx}] 未找到 div')
            continue
        
        div.scroll_to_see()
        time.sleep(0.5)
        
        # 检查div内的图片是否已被canvas替换
        html_snippet = page.run_js(f'''
            var div = document.getElementById('{idx:05d}.webp');
            if (!div) return 'NOT FOUND';
            var imgs = div.querySelectorAll('img');
            var canvases = div.querySelectorAll('canvas');
            var ds = div.dataset ? div.dataset.scrambleProcessed : 'no dataset';
            return JSON.stringify({{
                imgs: imgs.length,
                canvases: canvases.length,
                ds: ds || 'none',
                imgSrc: imgs.length > 0 ? imgs[0].src.substring(0, 80) : 'none',
                canvasSize: canvases.length > 0 ? canvases[0].width + 'x' + canvases[0].height : 'none'
            }});
        ''')
        log('INFO', f'[{idx}] {html_snippet}')
        
        # 截取整个div
        shot = div.screenshot(as_bytes=True)
        img = Image.open(io.BytesIO(shot))
        out_path = os.path.join(OUT_DIR, f'{idx:03d}_div.png')
        img.save(out_path)
        log('SUCCESS', f'[{idx}] {img.size[0]}x{img.size[1]} -> {out_path}')
        
    except Exception as e:
        log('ERROR', f'[{idx}] {e}')

site._close_browser()
log('INFO', f'完成！输出: {OUT_DIR}')
