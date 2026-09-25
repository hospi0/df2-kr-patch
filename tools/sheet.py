# -*- coding: utf-8 -*-
"""`work/vdp1/<태그>/` 의 스프라이트를 한 장의 «대조표»로 붙인다

  python tools/sheet.py <태그> [최대개수]
  -> work/shot/<태그>_sheet.png

★스샷·시트는 «줄여서» 읽는다 → [[feedback_downscale_before_reading_images]]
"""
import glob, os, sys

from PIL import Image, ImageDraw

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def main(tag, limit=40, cols=5, cw=150, ch=124):
    ps = sorted(glob.glob(os.path.join(ROOT, 'work', 'vdp1', tag, '*.png')),
                key=lambda p: int(os.path.basename(p)[3:5]))[:int(limit)]
    rows = (len(ps) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * cw, rows * ch), (18, 18, 34))
    d = ImageDraw.Draw(sheet)
    for k, p in enumerate(ps):
        im = Image.open(p)
        r = min((cw - 6) / im.width, (ch - 16) / im.height, 3)
        j = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.NEAREST)
        x, y = (k % cols) * cw + 3, (k // cols) * ch + 13
        sheet.paste(j, (x, y))
        n = os.path.basename(p).split('_')
        d.text((x, (k // cols) * ch + 2), '%s %s' % (n[0], n[1]), fill=(255, 240, 90))
    o = os.path.join(ROOT, 'work', 'shot', '%s_sheet.png' % tag)
    sheet.save(o)
    print(o, sheet.size, len(ps))


if __name__ == '__main__':
    main(*sys.argv[1:])
