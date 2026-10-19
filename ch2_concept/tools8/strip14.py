import time, sys
sys.path.insert(0, '/data/ch2_concept')
from PIL import Image, ImageFont
import sketch8 as S
F = ImageFont.truetype('/usr/share/fonts/google-noto-cjk/NotoSansSC-Medium.otf', 17)
f2 = ImageFont.truetype('/usr/share/fonts/google-noto-cjk/NotoSansSC-Regular.otf', 13)
TS = [40.0, 44.6, 45.55, 46.0, 46.6, 47.3, 48.1, 48.9, 49.5, 50.4, 51.0, 52.6, 54.0, 57.6]
W, H = 480, 270; out = Image.new('RGB', (7 * W + 6 * 6, 2 * H + 6), (11, 10, 28))
t0 = time.time()
for i, t in enumerate(TS):
    im = S.render(t, W, H, label='0:%05.2f' % t, font=F, small=f2)
    out.paste(im, ((i % 7) * (W + 6), (i // 7) * (H + 6)))
out.save('/tmp/strip14.png'); print('%.1f s' % (time.time() - t0))
