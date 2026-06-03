"""解码 jquery.photo-0.6.js 的 obfuscated eval，提取 descramble 逻辑"""
import re

js = open('temp/photo-0.6.js', 'r', encoding='utf-8').read()

# 键值表 (86 parts, 0-indexed)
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

# Extract encoded string from eval
idx = js.find('eval(function')
ret_idx = js.find('return _0x1c7b12;', idx)
after_return = js[ret_idx:]

# Find }( ... )
depth = 0
args_start = -1
for i, ch in enumerate(after_return):
    if ch == '}' and i+1 < len(after_return) and after_return[i+1] == '(':
        args_start = i + 2
        break

args_str = after_return[args_start:]
# Find matching closing )
depth = 1
end = 0
for i, ch in enumerate(args_str):
    if ch == '(':
        depth += 1
    elif ch == ')':
        depth -= 1
        if depth == 0:
            end = i
            break
args_str = args_str[:end]

# Parse the args - they're comma-separated but may contain nested commas in strings/arrays
# Pattern: (ENCODED_STRING, RADIX, COUNT, [ARRAY], ...)

# Find the encoded string (first arg in single quotes)
m = re.match(r"^'([^']*)'", args_str)
if m:
    encoded = m.group(1)
    rest = args_str[m.end():]
    print(f'Encoded string: {len(encoded)} chars')
    
    # Get radix
    m2 = re.match(r',(\d+)', rest)
    if m2:
        radix = int(m2.group(1))
        rest = rest[m2.end():]
        print(f'Radix: {radix}')
        
        # Get count  
        m3 = re.match(r',(\d+)', rest)
        if m3:
            count = int(m3.group(1))
            rest = rest[m3.end():]
            print(f'Count: {count}')
            
            # Get the replacement dictionary
            # The encoded string uses tokens like 'b', 'L', '5', 'B', etc.
            # Each token maps to keys[index]
            # Encoding: if index < radix, use index as-is
            #           if index >= 36, use fromCharCode(index + 29)
            
            # Let's try to decode by looking for token patterns
            # Tokens are separated by non-alphanumeric chars
            # Map: char 'b' (ASCII 98) when encoded could be index=37 (98-29-32?)
            
            # Actually, let me look at the encoding function:
            # e(c) = c < radix ? '' : e(int(c/radix)) + (c%radix > 35 ? 
            #        String.fromCharCode(c%radix + 29) : (c%radix).toString(36))
            #
            # Wait, this is the ENCODER. For DECODING:
            # The replacement 'word' for index c is:
            #   if c < count: k[c] (the key array element)
            #   
            # And in the encoded string, index c is represented as:
            #   e(c) where e encodes c in "radix" base
            #
            # For radix=36 (most common):
            #   single char '0'-'9', 'a'-'z' = 0-35
            #   So c directly maps to char in base-36
            #   
            # For radix=62:
            #   0-35: '0'-'9', 'a'-'z'
            #   36-61: 'A'-'Z' (via fromCharCode(c+29))
            
            # Let me decode by building a reverse map
            reverse_map = {}
            for c in range(count):
                if c < 10:
                    char = chr(ord('0') + c)  # 0-9
                elif c < 36:
                    char = chr(ord('a') + c - 10)  # a-z
                elif c < 36 + 26:
                    char = chr(c + 29)  # A-Z and some symbols
                else:
                    continue
                reverse_map[char] = keys[c] if c < len(keys) else f'[{c}]'
            
            print(f'Reverse map built ({len(reverse_map)} entries)')
            
            # Decode the encoded string
            # Pattern: replace \bTOKEN\b with corresponding value
            decoded = encoded
            # Sort by key length desc to avoid partial replacements
            sorted_keys = sorted(reverse_map.keys(), key=len, reverse=True)
            for token in sorted_keys:
                if token in '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ':
                    # Only replace word-boundary matches
                    decoded = re.sub(r'\b' + re.escape(token) + r'\b', reverse_map[token], decoded)
            
            with open('temp/decoded_js.txt', 'w', encoding='utf-8') as f:
                f.write(decoded)
            print(f'Decoded JS written to temp/decoded_js.txt ({len(decoded)} chars)')
            print('\nFirst 1000 chars:')
            print(decoded[:1000])
            print('\n...Last 500 chars:')
            print(decoded[-500:])
else:
    print(f'Could not parse args. First 300 chars:')
    print(args_str[:300])
