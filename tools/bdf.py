# -*- coding: utf-8 -*-
"""BDF 비트맵 폰트 직독 — TTF 래스터라이즈로 흉내내지 말 것.

→ [[feedback_pixel_font_use_bdf_not_ttf]]
"""
import io


def load(path):
    """유니코드 코드포인트 -> (w, h, xoff, yoff, [행비트마스크]) 와 폰트 지표."""
    glyphs = {}
    meta = {}
    enc = None
    bbx = None
    rows = None
    inbmp = False
    for line in io.open(path, encoding='latin1'):
        line = line.rstrip('\r\n')
        if inbmp:
            if line.startswith('ENDCHAR'):
                if enc is not None and enc >= 0:
                    glyphs[enc] = (bbx[0], bbx[1], bbx[2], bbx[3], rows)
                inbmp = False
                enc = None
            else:
                rows.append(line.strip())
            continue
        if line.startswith('ENCODING'):
            enc = int(line.split()[1])
        elif line.startswith('BBX'):
            bbx = tuple(int(x) for x in line.split()[1:5])
        elif line.startswith('BITMAP'):
            rows = []
            inbmp = True
        elif line.startswith('FONT_ASCENT'):
            meta['ascent'] = int(line.split()[1])
        elif line.startswith('FONT_DESCENT'):
            meta['descent'] = int(line.split()[1])
    return glyphs, meta


def render(g, ascent, cell=16, shift_x=0, shift_y=0):
    """글리프를 cell×cell 격자(0/1)로. 베이스라인은 위에서 ascent 픽셀 아래."""
    w, h, xoff, yoff, rows = g
    px = [[0] * cell for _ in range(cell)]
    top = ascent - h - yoff + shift_y
    left = xoff + shift_x
    nbytes = (w + 7) // 8
    for i, hx in enumerate(rows):
        if not hx:
            continue
        v = int(hx, 16)
        total = nbytes * 8
        y = top + i
        if not (0 <= y < cell):
            continue
        for x in range(w):
            if (v >> (total - 1 - x)) & 1:
                xx = left + x
                if 0 <= xx < cell:
                    px[y][xx] = 1
    return px
