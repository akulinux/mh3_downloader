"""解码 jquery.photo-0.6.js - 完整提取eval参数"""
import re, json

js = open('temp/photo-0.6.js', 'r', encoding='utf-8').read()

# 键值表
keys = ['', '', 'dataset', 'scrambleProcessed', 'var', 'if', 'id', 'true', 
        'width', 'style', '', 'function', '', '', '', '', '', '', '', 'console',
        'display', '', '', '', '', '', 'onImageLoadedForNew', '', '', '', '', 
        'canvas', 'return', 'void', 'parseInt', 'block', 'parentNode', 'next',
        'log', 'getContext', '2d', 'height', 'offsetWidth', 'split', 'aid',
        'window', 'btoa', 'scramble_image_for_new', 'length', 'false', 'src',
        'indexOf', 'gif', 'none', 'complete', 'onload', 'nextElementSibling',
        'CANVAS', 'tagName', 'clearRect', 'else', 'document', 'createElement',
        'after', 'naturalWidth', 'naturalHeight', 'warn', 'setTimeout', '100',
        'px', 'attr', 'data', 'chapter', 'includes', '_', 'pop', 'try', 'for',
        'get_num', 'Math', 'floor', 'drawImage', 'addClass', 'hide', 'catch',
        'error']

# Extract eval args
idx = js.find('eval(function')
ret_idx = js.find('return _0x1c7b12;', idx)
after_return = js[ret_idx:]

# Find }(
for i, ch in enumerate(after_return):
    if ch == '}' and i+1 < len(after_return) and after_return[i+1] == '(':
        args_start = i + 2
        break

args = after_return[args_start:]
# Find matching )
depth = 1
end = 0
for i, ch in enumerate(args):
    if ch == '(': depth += 1
    elif ch == ')':
        depth -= 1
        if depth == 0:
            end = i
            break
args = args[:end]

with open('temp/eval_args.txt', 'w', encoding='utf-8') as f:
    f.write('Full args string:\n')
    f.write(args)
    f.write('\n\n=== Split by outermost commas ===\n')
    
    # Split by commas at depth 0
    parts = []
    depth = 0
    current = ''
    for ch in args:
        if ch == ',' and depth == 0:
            parts.append(current)
            current = ''
        else:
            if ch in '({[': depth += 1
            elif ch in ')}]': depth -= 1
            current += ch
    parts.append(current)
    
    for i, p in enumerate(parts):
        f.write(f'\nArg[{i}]: {p[:200]}\n')

print('Written to temp/eval_args.txt')
