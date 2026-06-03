"""
Use browser to execute get_num() and capture correct N values + descrambled images.
"""
import os, sys, time, base64, re, io
sys.path.insert(0, '.')
from PIL import Image
from src.sites.comic18 import Comic18Site
from src.utils import log, ensure_dir

AID = '1443962'
OUT_DIR = 'temp/browser_captured'
ensure_dir(OUT_DIR)

log('INFO', f'Starting browser for AID={AID}...')
site = Comic18Site()
site._ensure_session()

page = site._browser
log('INFO', f'Navigating to /photo/{AID}...')
page.get(f'https://18comic.vip/photo/{AID}')

# Wait for Cloudflare + images to load
log('INFO', 'Waiting for page to fully load (30s)...')
time.sleep(30)

# Scroll down to trigger lazy loading
log('INFO', 'Scrolling to load all images...')
for i in range(5):
    page.run_js('window.scrollBy(0, 2000)')
    time.sleep(2)

# Now execute JS to get N values for each image
log('INFO', 'Extracting get_num values...')
js_code = """
(function() {
    var results = [];
    var imgs = document.querySelectorAll('img.scramble-page, div.scramble-page img');
    if (imgs.length === 0) {
        imgs = document.querySelectorAll('img[data-chapter-aid]');
    }
    if (imgs.length === 0) {
        // Try all images in the chapter area
        imgs = document.querySelectorAll('#album-photo img, .container img, .photo img');
    }
    
    var aid = window.aid || '""" + AID + """';
    
    for (var i = 0; i < imgs.length; i++) {
        var img = imgs[i];
        var src = img.src || '';
        var chapterAid = img.getAttribute('data-chapter-aid') || '';
        
        // Get filename from src
        var filename = '';
        var match = src.match(/(\\d+)\\.(webp|jpg|png)/i);
        if (match) {
            filename = match[1];
        }
        
        // Also try parent id
        var parent = img.parentNode;
        var parentId = parent ? (parent.id || '') : '';
        
        var n_value = -1;
        if (typeof get_num === 'function' && chapterAid && filename) {
            try {
                n_value = get_num(btoa(chapterAid), btoa(filename));
            } catch(e) {
                n_value = -2; // error
            }
        }
        
        // Try to get canvas data
        var canvasData = '';
        var canvas = img.nextElementSibling;
        if (canvas && canvas.tagName === 'CANVAS' && canvas.width > 0) {
            try {
                canvasData = canvas.toDataURL('image/webp', 1.0).substring(0, 100);
            } catch(e) {}
        }
        
        results.push({
            index: i,
            src: src.substring(src.lastIndexOf('/') + 1),
            chapterAid: chapterAid,
            filename: filename,
            parentId: parentId,
            get_num_result: n_value,
            canvasWidth: canvas ? canvas.width : 0,
            hasCanvas: !!canvasData,
            dataset_processed: img.dataset ? img.dataset.scrambleProcessed : ''
        });
    }
    
    return JSON.stringify(results, null, 2);
})();
"""

try:
    result_json = page.run_js(js_code)
    print("=== get_num results ===")
    print(result_json)
    
    with open(os.path.join(OUT_DIR, 'get_num_results.json'), 'w', encoding='utf-8') as f:
        f.write(result_json)
except Exception as e:
    log('ERROR', f'JS execution failed: {e}')

# Try to also capture canvases as images
log('INFO', 'Capturing canvas images...')
capture_js = """
(function() {
    var results = [];
    var canvases = document.querySelectorAll('canvas');
    for (var i = 0; i < canvases.length; i++) {
        var c = canvases[i];
        if (c.width > 0) {
            try {
                results.push({
                    index: i,
                    width: c.width,
                    height: c.height,
                    dataUrl: c.toDataURL('image/png')
                });
            } catch(e) {
                results.push({index: i, error: e.message});
            }
        }
    }
    return JSON.stringify({count: results.length});
})();
"""

try:
    count_json = page.run_js(capture_js)
    print(f"\nCanvas count response: {count_json}")
except Exception as e:
    log('ERROR', f'Canvas capture failed: {e}')

log('INFO', 'Closing browser...')
site._close_browser()
log('INFO', 'Done!')
