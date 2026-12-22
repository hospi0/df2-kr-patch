# -*- coding: utf-8 -*-
"""전투 작전 화면 UI 그림(BT_PTN.BIN 0x5E3800, VLZ2 640×128 + 끝 UAD 잘라 쓰는 표) 한글화 (2026-12-22)

  python tools/build_btui.py          # 미리보기 work/btui/
  python tools/build_btui.py --write  # work/tmp1222/build/BT_PTN.BIN 에 다시 넣기

찾은 경위: 스테이트 LWRAM 에서 스프라이트 크기(120×24·96×32)가 모인 «잘라 쓰는 표»(머리 'UAD')를 찾고,
그 표 바이트를 디스크에서 찾으니 BT_PTN.BIN 0x5E6BD0 = 0x5E3800 VLZ2 그림의 슬롯7.
풀개·인코더 = Terra(terra-kr-patch/tools/vly_decode.py·vly_encode.py) 완전 해독판. ⛔DF2 tools/vlz2.py 는 1층만.
잘라 쓰는 표(x,y,w,h,cx,cy ×32 B): 作戦選択 (0x170,0x50,120,24) · 第1 (0xB0,0x50,96,32) · 第2 (0x110,0x50,96,32)
  · 引き分け (0x200,0x00,128,24) · 一騎討ち (0x200,0x18,128,24)
"""
import os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, 'C:/claude/project/terra-kr-patch/tools')
import vly_decode as V

OFF, END = 0x5E3800, 0x5E7000
FONT = os.environ.get('BTUI_FONT', 'C:/claude/utils/font/nanum-gothic/NanumGothicBold.ttf')   # 12-22 «너무 굵어서 안읽힘» → 견본1
OUTLINE8 = os.environ.get('BTUI_OUT8') == '1'
THR = int(os.environ.get('BTUI_THR', '128'))
BANNERS = [('작전선택', 0x170, 0x50, 120, 24), ('일대일대결', 0x200, 0x18, 128, 24), ('무승부', 0x200, 0x00, 128, 24)]
BOXES = [(0xB0, 0x50), (0x110, 0x50)]
GLYPH = {1, 5, 6, 7, 8, 9, 15}


def load():
    d = open(os.path.join(ROOT, 'work', 'jp', 'BT_PTN.BIN'), 'rb').read()
    r = V.decode(d[OFF:END], END - OFF)
    return r


def make_plate(px, w, x0, y0, W, H, rows, keep=4):
    """★빈 판(12-22 하스피 «빈판 깔끔하게 만들고 하라니까») — 낱장 글자 지우기 금지.
    판 = 줄마다 [왼쪽 테두리 keep칸] + 몸통 단색(그 줄 몸통 최빈 바이트) + [오른쪽 테두리 keep칸].
    rows = 판이 있는 줄 범위(그 밖 줄은 글자가 삐져나온 것뿐이라 투명 0)."""
    out = []
    for y in range(H):
        row = [px[(y0 + y) * w + x0 + x] for x in range(W)]
        hi = row[0] & 0xF0                         # ★투명 = 아랫자리 0 (윗자리는 색 뱅크 — 그대로)
        if y not in rows:
            out.append([hi] * W); continue
        nz = [x for x in range(W) if row[x] & 15]
        a, b = nz[0], nz[-1]
        body = collections.Counter(row[a + keep:b - keep + 1]).most_common(1)[0][0]
        out.append([hi] * a + row[a:a + keep] + [body] * (b - a + 1 - 2 * keep) + row[b - keep + 1:b + 1] + [hi] * (W - 1 - b))
    return out


def lay_plate(px, w, plate, x0, y0):
    for y, row in enumerate(plate):
        for x, v in enumerate(row):
            px[(y0 + y) * w + x0 + x] = v


def plates(px, w):
    """판 3장 → 2벌: 作戦選択 판 하나, 引き分け·一騎討ち 공용 판 하나(같은 모양 — 두 장 비교해 확인)"""
    p_sak = make_plate(px, w, 0x170, 0x50, 120, 24, range(3, 21))
    p_a = make_plate(px, w, 0x200, 0x00, 128, 24, range(2, 22))
    p_b = make_plate(px, w, 0x200, 0x18, 128, 24, range(2, 22))
    nd = sum(1 for y in range(24) for x in range(128) if p_a[y][x] != p_b[y][x])
    assert nd <= 2, ('引き分け·一騎討ち 판 모양이 다름', nd)    # 원본도 오른쪽 위 모서리 1화소×2줄만 다르다
    return {'작전선택': p_sak, '공용': p_a}


def render(text, W, H, size, shear=0.28):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(FONT, size)
    im = Image.new('L', (W * 3, H * 3), 0)
    ImageDraw.Draw(im).text((4, 0), text, font=f, fill=255)
    bb = im.getbbox(); im = im.crop(bb)
    # 기울이기(오른쪽 위로)
    tw, th = im.size
    sh = Image.new('L', (tw + int(th * shear) + 2, th), 0)
    for y in range(th):
        off = int((th - 1 - y) * shear)
        sh.paste(im.crop((0, y, tw, y + 1)), (off, y))
    return sh


def shade(mask, x, y, th):
    """획 입체 음영(원본 실측: 주황 8 몸통, 위 가장자리만 밝게 9·f, 아래·오른쪽 어둡게 6·5, 아래쪽 몸통 7)"""
    up = not mask(x, y - 1); lf = not mask(x - 1, y)
    dn = not mask(x, y + 1); rt = not mask(x + 1, y)
    if up and lf: return 15
    if up: return 9
    if dn and rt: return 5
    if dn or rt: return 6
    if lf: return 9 if y < th // 2 else 8
    return 8 if y < th * 2 // 3 else 7


def draw_banner(px, w, text, x0, y0, W, H):
    """굵은 고딕 + 기울임 + 세로 그라데이션(위 9·f → 8 → 7·6) + 둘레 1px 어두운 테두리(1)"""
    top, bot = 3, 19
    best = None
    for size in range(30, 10, -1):
        im = render(text, W, H, size, shear=0.25)
        if im.size[1] <= bot - top - 1 and im.size[0] <= W - 32:
            best = im; break
    im = best.point(lambda v: 255 if v >= THR else 0)
    tw, th = im.size
    ox = x0 + (W - tw) // 2 - 1; oy = y0 + top + 1 + (bot - top - 1 - th) // 2
    m = im.load()
    ins = lambda x, y: 0 <= x < tw and 0 <= y < th and m[x, y]
    for y in range(-1, th + 1):                     # 테두리(8방향) + 오른쪽 아래 그림자
        for x in range(-1, tw + 2):
            if ins(x, y): continue
            if ins(x - 1, y - 1) or (OUTLINE8 and any(ins(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))):
                p = (oy + y) * w + ox + x
                px[p] = (px[p] & 0xF0) | 1
    for y in range(th):
        t = y / max(1, th - 1)
        for x in range(tw):
            if ins(x, y):
                c = 15 if (t < 0.12 and not ins(x, y - 1)) else 9 if t < 0.30 else 8 if t < 0.70 else 7 if t < 0.88 else 6
                p = (oy + y) * w + ox + x
                px[p] = (px[p] & 0xF0) | c


def draw_box(px, w, x0, y0):
    """第 → 제 : F12 우리 한글 12×12 를 원본과 같은 채움(2)·그림자(5)로"""
    import font as F, charmap as C
    cm = C.load(); f12 = open(os.path.join(ROOT, 'work', 'build', 'SATURN.F12'), 'rb').read()
    rows = F.full_rows(f12, cm['제']['idx'])
    gx, gy = x0 + 9, y0 + 7                         # 원본 第 칸(실측)
    hi = px[(y0 + 16) * w + x0 + 40] & 0xF0
    body = collections.Counter(px[(y0 + y) * w + x0 + x] for y in range(6, 24) for x in range(30, 80)).most_common(1)[0][0]
    # ★第 잉크 = 열 9~21(+그림자 22), 숫자는 열 23부터 — 지우기는 열 8~22 까지만(12-22 «제2는 2자 잘림»)
    for y in range(-1, 15):                           # 원래 第 지우기(채움 2·그림자 5)
        for x in range(-1, 14):
            p = (gy + y) * w + gx + x
            if (px[p] & 15) in (2, 5):
                px[p] = body
    for y in range(12):
        for x in range(12):
            if (rows[y] >> (11 - x)) & 1:
                q = (gy + y + 1) * w + gx + x + 1
                if not ((rows[y + 1] >> (11 - x - 1)) & 1 if y + 1 < 12 and x + 1 < 12 else 0):
                    px[q] = (px[q] & 0xF0) | 5
    for y in range(12):
        for x in range(12):
            if (rows[y] >> (11 - x)) & 1:
                p = (gy + y) * w + gx + x
                px[p] = (px[p] & 0xF0) | 2


def build():
    r = load(); w, h = r['w'], r['h']; px = bytearray(r['px'])
    P = plates(bytes(px), w)
    for text, x0, y0, W, H in BANNERS:
        lay_plate(px, w, P['작전선택' if text == '작전선택' else '공용'], x0, y0)
        draw_banner(px, w, text, x0, y0, W, H)
    for x0, y0 in BOXES:
        draw_box(px, w, x0, y0)
    return r, px


def preview(r, px, name):
    from PIL import Image
    w, h = r['w'], r['h']
    im = Image.new('P', (w, h)); im.putdata(bytes(px)); im.putpalette(list(r['pal'][:768]))
    im = im.convert('RGB')
    im.crop((0xB0, 0, w, 0x78)).resize(((w - 0xB0) * 4, 0x78 * 4), Image.NEAREST).save(os.path.join(ROOT, 'work', 'btui', name))


def write(out_dir):
    """다시 압축 + 슬롯7(UAD 잘라 쓰는 표) 그대로 옮겨 붙이기 — 크기 0x3800 안, 시작 위치 그대로"""
    import struct, vly_encode as E
    src = open(os.path.join(ROOT, 'work', 'jp', 'BT_PTN.BIN'), 'rb').read()
    org = src[OFF:END]
    s7o = struct.unpack_from('<I', org, 0x3C)[0]
    s7 = org[s7o:].rstrip(b'\0')
    s7 += b'\0' * (-len(s7) % 4)
    assert s7[:4] == b'UAD\0'
    r, px = build()
    enc = E.encode(bytes(px), r['w'], r['h'], org, r['pal'], b'')
    # ★표는 «원래 자리 0x33D0» 그대로 — 헤더 슬롯7 로 찾든 고정 위치로 찾든 둘 다 맞게
    assert len(enc) <= s7o, ('표 자리 침범', hex(len(enc)), hex(s7o))
    enc = bytearray(enc + b'\0' * (s7o - len(enc)) + s7)
    struct.pack_into('<I', enc, 0x3C, s7o)
    enc = bytes(enc)
    assert len(enc) <= END - OFF, ('넘침', hex(len(enc)))
    r2 = V.decode(enc, len(enc))
    assert bytes(r2['px']) == bytes(px), '왕복 불일치'
    n7 = struct.unpack_from('<I', enc, 0x3C)[0]
    assert enc[n7:n7 + len(s7)] == s7 and enc[:0x14] == org[:0x14] and enc[0x18:0x20] == org[0x18:0x20]
    blob = bytearray(src)
    blob[OFF:END] = enc + b'\0' * (END - OFF - len(enc))
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, 'BT_PTN.BIN'), 'wb').write(blob)
    print('BT_PTN.BIN 0x%X: %d B (원래 그림+표 %d B, 자리 %d B) 왕복 ✅ 표 0x%X→0x%X'
          % (OFF, len(enc), s7o + len(org[s7o:].rstrip(b'\0')), END - OFF, s7o, n7))
    diff = [i for i in range(len(src)) if src[i] != blob[i]]
    print('바뀐 범위 0x%X~0x%X (그림 자리 밖 0)' % (diff[0], diff[-1]))
    assert OFF <= diff[0] and diff[-1] < END


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--write' in sys.argv:
        write(sys.argv[sys.argv.index('--write') + 1] if len(sys.argv) > sys.argv.index('--write') + 1
              else os.path.join(ROOT, 'work', 'tmp1222', 'build'))
    elif '--plate' in sys.argv:
        r = load(); px = bytearray(r['px']); P = plates(bytes(px), r['w'])
        for text, x0, y0, W, H in BANNERS:
            lay_plate(px, r['w'], P['작전선택' if text == '작전선택' else '공용'], x0, y0)
        preview(r, px, '3_빈판_x4.png'); print('-> work/btui/3_빈판_x4.png')
    else:
        r = load(); preview(r, bytearray(r['px']), '0_원본_x4.png')
        r2, px = build(); preview(r2, px, '1_한글_x4.png')
        print('-> work/btui/0_원본_x4.png · 1_한글_x4.png')
