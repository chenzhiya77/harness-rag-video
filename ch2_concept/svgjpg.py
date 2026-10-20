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
