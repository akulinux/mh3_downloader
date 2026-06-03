import re, os
html = open('temp/debug_html.txt', 'r', encoding='utf-8').read()

# Find all script tags with src
scripts = re.findall(r'<script[^>]*src=["\']([^"\']+)["\'][^>]*>', html)
print('External scripts:')
for s in scripts:
    print(f'  {s}')

print()
# Find inline scripts
inlines = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
print(f'Inline scripts: {len(inlines)}')
for i, s in enumerate(inlines):
    if len(s.strip()) > 0 and ('get_num' in s or 'function ' in s[:100] or 'var ' in s[:100]):
        print(f'\n--- Inline {i} ({len(s)} chars) ---')
        print(s[:1000])
