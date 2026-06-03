"""修复版解码器：只替换映射到非空键值的token"""
import re

with open('temp/eval_args.txt', 'r', encoding='utf-8') as f:
    args_text = f.read()

m = re.search(r"Arg\[0\]:\s*(.+)", args_text)
encoded = m.group(1).strip()
if encoded.startswith("'") and encoded.endswith("'"):
    encoded = encoded[1:-1]
encoded = encoded.encode('raw_unicode_escape').decode('unicode_escape')

# 完整键值表 (0-85)，radix=62
keys = [
    # 0-9: digits
    '', '', 'dataset', 'scrambleProcessed', 'var', 'if', 'id', 'true', 'width', 'style',
    # 10-19: a-j
    '', 'function', '', '', '', '', '', '', '', 'console',
    # 20-29: k-t
    'display', '', '', '', '', 'onImageLoadedForNew', '', '', '', '',
    # 30-35: u-z
    '', 'canvas', 'return', 'void', 'parseInt', 'block',
    # 36-45: A-J (fromCharCode(c+29))
    'parentNode', 'next', 'log', 'getContext', '2d', 'height', 'offsetWidth', 'split', 'aid', 'window',
    # 46-55: K-T
    'btoa', 'scramble_image_for_new', 'length', 'false', 'src', 'indexOf', 'gif', 'none', 'complete', 'onload',
    # 56-61: U-Z
    'nextElementSibling', 'CANVAS', 'tagName', 'clearRect', 'else', 'document',
    # 62-85: 10-1n (two-char encodings)
    'createElement', 'after', 'naturalWidth', 'naturalHeight', 'warn', 'setTimeout', '100',
    'px', 'attr', 'data', 'chapter', 'includes', '_', 'pop', 'try', 'for',
    'get_num', 'Math', 'floor', 'drawImage', 'addClass', 'hide', 'catch', 'error'
]

# 构建char_to_key: 只包含非空键值
char_to_key = {}
for c in range(86):
    if not keys[c]:
        continue  # skip empty keys (these chars are variable names)
    if c < 10:
        ch = chr(ord('0') + c)
    elif c < 36:
        ch = chr(ord('a') + c - 10)
    else:
        ch = chr(c + 29)
    char_to_key[ch] = keys[c]

# Also add two-char tokens (c>=62)
# These appear in the original as multi-char like '10', '1a', etc.
# We need to find and replace these patterns
# Two-char tokens: 6? → range(62, 86), format depends on base-62 encoding
two_char_map = {}
for c in range(62, 86):
    if not keys[c]:
        continue
    # e(int(c/62)) + e(c%62)
    hi = c // 62  # either 1 (for c<124)
    lo = c % 62
    if hi < 10: hi_c = chr(ord('0') + hi)
    elif hi < 36: hi_c = chr(ord('a') + hi - 10)
    else: hi_c = chr(hi + 29)
    if lo < 10: lo_c = chr(ord('0') + lo)
    elif lo < 36: lo_c = chr(ord('a') + lo - 10)
    else: lo_c = chr(lo + 29)
    two_char_map[hi_c + lo_c] = keys[c]

# Decode: first replace two-char tokens, then single-char tokens
decoded = encoded

# Replace two-char tokens (longer first to avoid conflicts)
for token, replacement in sorted(two_char_map.items(), key=lambda x: -len(x[0])):
    decoded = decoded.replace(token, replacement)

# Replace single-char tokens
for token, replacement in char_to_key.items():
    # Only replace at word boundaries
    decoded = re.sub(r'\b' + re.escape(token) + r'\b', replacement, decoded)

with open('temp/decoded_scramble_v2.js', 'w', encoding='utf-8') as f:
    f.write(decoded)

print(f'Done: {len(decoded)} chars -> temp/decoded_scramble_v2.js')
