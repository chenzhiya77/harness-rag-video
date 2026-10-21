"""svgjpg — 把 PNG / PIL 图转成「SVG 包一层 JPEG」：GitHub 连接只能推文本，二进制图这样包一下再进仓库"""
import base64, io
from PIL import Image


def write(src, dst, quality=86, note=''):
    im = (src if isinstance(src, Image.Image) else Image.open(src)).convert('RGB'); w, h = im.size
    b = io.BytesIO(); im.save(b, 'JPEG', quality=quality, optimize=True, progressive=True)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d"><!-- %s -->'
                '<image width="%d" height="%d" href="data:image/jpeg;base64,%s"/></svg>'
                % (w, h, w, h, note, w, h, base64.b64encode(b.getvalue()).decode()))
    return len(b.getvalue())


def read(src):
    """反过来：从 write() 写出的 SVG 里取回那张 JPEG（PIL 图）"""
    s = open(src, encoding='utf-8').read(); i = s.index('base64,') + 7
    return Image.open(io.BytesIO(base64.b64decode(s[i:s.index('"', i)]))).convert('RGB')


if __name__ == '__main__':
    # python3 svgjpg.py thumb 源图(.svg / .png / .jpg) 目标.svg [宽 高]：缩成预演弹窗用的缩略图（默认 640×360）
    import os, sys
    if len(sys.argv) >= 4 and sys.argv[1] == 'thumb':
        src, dst = sys.argv[2], sys.argv[3]; w, h = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) >= 6 else (640, 360)
        im = (read(src) if src.endswith('.svg') else Image.open(src).convert('RGB')).resize((w, h), Image.LANCZOS)
        n = write(im, dst, note='%s 缩到 %d×%d 的 JPEG，包成 SVG 是为了能走纯文本推送' % (os.path.basename(src), w, h))
        print(dst, n // 1024, 'KB jpeg')
    else:
        print(__doc__)
