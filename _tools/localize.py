"""Localize remaining external URLs in HTML and JS files."""
import re, glob, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

# Google Fonts Archivo woff2 -> local filename
GSTATIC_MAP = {
    'https://fonts.gstatic.com/s/archivo/v19/k3k6o8UDI-1M0wlSV9XAw6lQkqWY8Q82sJaRE-NWIDdgffTTBjNZ-BdpF0s.woff2': 'k3k6o8UDI-1M0wlSV9XAw6lQkqWY8Q82sJaRE-NWIDdgffTTBjNZ-BdpF0s.woff2',
    'https://fonts.gstatic.com/s/archivo/v19/k3k6o8UDI-1M0wlSV9XAw6lQkqWY8Q82sJaRE-NWIDdgffTTBjNZ-RdpF0s.woff2': 'k3k6o8UDI-1M0wlSV9XAw6lQkqWY8Q82sJaRE-NWIDdgffTTBjNZ-RdpF0s.woff2',
    'https://fonts.gstatic.com/s/archivo/v19/k3k6o8UDI-1M0wlSV9XAw6lQkqWY8Q82sJaRE-NWIDdgffTTBjNZ9xdp.woff2': 'k3k6o8UDI-1M0wlSV9XAw6lQkqWY8Q82sJaRE-NWIDdgffTTBjNZ9xdp.woff2',
}

# framerusercontent images still in JS chunks -> local filename
JS_IMG_MAP = {
    'https://framerusercontent.com/images/Gq6GZCOaAQuckb17WVAPj1ako.svg': 'Gq6GZCOaAQuckb17WVAPj1ako.svg',
    'https://framerusercontent.com/images/Gq6GZCOaAQuckb17WVAPj1ako.svg?scale-down-to=1024': 'Gq6GZCOaAQuckb17WVAPj1ako.svg',
    'https://framerusercontent.com/images/Gq6GZCOaAQuckb17WVAPj1ako.svg?scale-down-to=512': 'Gq6GZCOaAQuckb17WVAPj1ako.svg',
    'https://framerusercontent.com/images/b8ncWvdsQYabCaKijhuIxUYtIk.png': 'b8ncWvdsQYabCaKijhuIxUYtIk.png',
    'https://framerusercontent.com/images/b8ncWvdsQYabCaKijhuIxUYtIk.png?scale-down-to=1024': 'b8ncWvdsQYabCaKijhuIxUYtIk.png',
    'https://framerusercontent.com/images/b8ncWvdsQYabCaKijhuIxUYtIk.png?scale-down-to=512': 'b8ncWvdsQYabCaKijhuIxUYtIk.png',
    'https://framerusercontent.com/images/biBx2mjNDIQwbvSYzuZnOWYV4.svg': 'biBx2mjNDIQwbvSYzuZnOWYV4.svg',
    'https://framerusercontent.com/images/biBx2mjNDIQwbvSYzuZnOWYV4.svg?scale-down-to=1024': 'biBx2mjNDIQwbvSYzuZnOWYV4.svg',
    'https://framerusercontent.com/images/biBx2mjNDIQwbvSYzuZnOWYV4.svg?scale-down-to=512': 'biBx2mjNDIQwbvSYzuZnOWYV4.svg',
    'https://framerusercontent.com/images/Mcow003YrGfCHn92lZX9zNjrjRY.svg': 'Mcow003YrGfCHn92lZX9zNjrjRY.svg',
    'https://framerusercontent.com/images/Mcow003YrGfCHn92lZX9zNjrjRY.svg?scale-down-to=1024': 'Mcow003YrGfCHn92lZX9zNjrjRY.svg',
    'https://framerusercontent.com/images/Mcow003YrGfCHn92lZX9zNjrjRY.svg?scale-down-to=512': 'Mcow003YrGfCHn92lZX9zNjrjRY.svg',
}

# --- Rewrite HTML files ---
all_html = ['index.html'] + glob.glob('*/index.html') + glob.glob('*/*/index.html')

for filepath in all_html:
    sep_count = filepath.replace('\\', '/').count('/')
    prefix = '../' * sep_count

    with open(filepath, encoding='utf-8') as f:
        html = f.read()
    original = html

    # 1. Remove Framer analytics script tag
    html = re.sub(r'<script[^>]*events\.framer\.com[^>]*></script>', '', html)

    # 2. Remove Google Fonts preconnect
    html = html.replace('<link href="https://fonts.gstatic.com" rel="preconnect" crossorigin>', '')

    # 3. Rewrite Google Fonts woff2 -> local
    for url, filename in GSTATIC_MAP.items():
        html = html.replace(url, f'{prefix}_cdn/fonts/{filename}')

    if html != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html)
        print(f'Rewrote HTML: {filepath}')
    else:
        print(f'No changes:   {filepath}')

print()

# --- Rewrite JS files ---
for jsfile in glob.glob('_cdn/js/*.mjs'):
    with open(jsfile, encoding='utf-8', errors='replace') as f:
        content = f.read()
    original = content
    for url, filename in JS_IMG_MAP.items():
        content = content.replace(url, f'../images/{filename}')
    if content != original:
        with open(jsfile, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f'Rewrote JS:   {jsfile}')

print()
print('Done.')
