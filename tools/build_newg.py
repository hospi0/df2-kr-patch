# -*- coding: utf-8 -*-
"""`DF2_NEWG.CHM` 의 «구운 일본어 판»을 한글로 바꾼다 (국가명판 · 나라선택)

  python tools/build_newg.py            # 미리보기 PNG (work/newg/)
  python tools/build_newg.py --write    # `work/build_chm/DF2_NEWG.CHM` 에 반영

## 대상
| 멤버 | 크기 | 내용 |
|---|---|---|
| #1 @0x012DB4 | 112×160 | 국가명판 **8장**(각 112×20 세로로 쌓임) |
| #3 @0x013FD4 | 128×32  | 「国を選んでください」 |

## 밑그림
`DVE ` 코덱이 미규명이라 원본을 못 푼다 → **실기 스테이트 VDP1 VRAM** 에서 가져온다
(`지도.state`: 국가명판 `0x08000`, 나라선택 `0x0C600`).
안쪽이 **단색**이라 «글자에 쓰인 인덱스»만 바탕으로 바꾸면 깨끗한 빈 판이 된다.
⚠️그 인덱스가 테두리·장식에 안 쓰였는지 검사한 뒤에 지운다 → `tools/clean_plates.py`

## 글자
`SATURN.F12` 전각 12×12 글리프를 그대로 찍는다(게임과 같은 폰트라 이질감이 없다).
안쪽 폭에 맞춰 **가운데 정렬**. 원문에 공백이 없으므로 한글도 붙여 쓴다.
"""
import io, json, os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dump_state

STATE = os.path.join(ROOT, 'my files', '새 폴더', '버그', '그래픽', '지도.state')

PLATE = dict(addr=0x08000, w=112, h=160, one=20, bg=2, ink=(13, 14, 15),
             x0=9, x1=102, ty=4, member=1)
SEL = dict(addr=0x0C600, w=128, h=32, bg=4, ink=(1,),
           x0=9, x1=119, ty=10, member=3)
# 「Ⓐ決 定 Ⓑキャンセル」 — 바탕이 **투명**이라 글자 인덱스(1·2·3)만 0 으로 지우면 된다.
#   ⛔원(Ⓐ Ⓑ, x0~17 · x61~78)은 그림이니 건드리지 않는다.
AB = dict(state='소개.state1', addr=0x0B9C0, w=144, h=24, bg=0, ink=(1, 2, 3),
          ty=4, member=4, parts=[(22, '결정'), (83, '취소')])

# 판 순서 = 원문 그대로
NAMES = ['하이랜드왕국', '트래드노아왕국', '토파즈왕국', '이즈모국',
         '보자크국', '판다리아왕국', '문팰리스왕국', '트리스탄제국']
SEL_TEXT = '나라를선택하세요'


def glyph(f, cm, ch):
    i = cm[ch]['idx']
    b = f[160 * 12 + i * 18: 160 * 12 + i * 18 + 18]
    bits = ''.join(format(x, '08b') for x in b)
    return [bits[y * 12:(y + 1) * 12] for y in range(12)]


def draw(px, f, cm, s, x0, x1, ty, ink):
    """`x0`~`x1` 안에 가운데 정렬로 찍는다"""
    n = len(s)
    sx = x0 + ((x1 - x0 + 1) - n * 12) // 2
    for k, ch in enumerate(s):
        g = glyph(f, cm, ch)
        for dy in range(12):
            for dx in range(12):
                if g[dy][dx] == '1':
                    X, Y = sx + k * 12 + dx, ty + dy
                    if 0 <= Y < len(px) and 0 <= X < len(px[0]):
                        px[Y][X] = ink


def grab(v, a, w, h):
    return [[((v[a + (y * w + x) // 2] >> 4) if x % 2 == 0
              else (v[a + (y * w + x) // 2] & 15)) for x in range(w)] for y in range(h)]


def main():
    from PIL import Image
    write = '--write' in sys.argv
    dump_state.main(STATE)
    v = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
    cram = open(os.path.join(ROOT, 'work', 'mem', 'CRAM.bin'), 'rb').read()
    f = open(os.path.join(ROOT, 'work', 'build', 'SATURN.F12'), 'rb').read()
    cm = json.load(io.open(os.path.join(ROOT, 'work', 'build', 'charmap.json'), encoding='utf-8'))
    out = os.path.join(ROOT, 'work', 'newg')
    os.makedirs(out, exist_ok=True)

    def c555(x):
        return ((x & 0x1F) << 3, ((x >> 5) & 0x1F) << 3, ((x >> 10) & 0x1F) << 3)

    made = {}
    # ── 국가명판
    P = PLATE
    px = grab(v, P['addr'], P['w'], P['h'])
    base = [[P['bg'] if px[y][x] in P['ink'] else px[y][x] for x in range(P['w'])]
            for y in range(P['one'])]
    new = []
    for n, name in enumerate(NAMES):
        row = [r[:] for r in base]
        draw(row, f, cm, name, P['x0'], P['x1'], P['ty'], 15)
        new += row
    made[P['member']] = new
    # ── 나라선택
    S = SEL
    q = grab(v, S['addr'], S['w'], S['h'])
    sel = [[S['bg'] if q[y][x] in S['ink'] else q[y][x] for x in range(S['w'])]
           for y in range(S['h'])]
    draw(sel, f, cm, SEL_TEXT, S['x0'], S['x1'], S['ty'], 1)
    made[S['member']] = sel
    # ── Ⓐ결정 Ⓑ취소 (소개 화면 아래) — 다른 스테이트에서 가져온다
    dump_state.main(os.path.join(ROOT, 'my files', '새 폴더', '버그', '그래픽', AB['state']))
    v2 = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
    ab = grab(v2, AB['addr'], AB['w'], AB['h'])
    ab = [[AB['bg'] if ab[y][x] in AB['ink'] else ab[y][x] for x in range(AB['w'])]
          for y in range(AB['h'])]
    for sx, s in AB['parts']:
        draw(ab, f, cm, s, sx, sx + len(s) * 12 - 1, AB['ty'], 1)
    made[AB['member']] = ab

    for mid, g, bank in ((P['member'], made[P['member']], 0x0000 // 2),
                         (S['member'], made[S['member']], 0x0020 // 2),
                         (AB['member'], made[AB['member']], 0x0010 // 2)):
        pal = [c555(struct.unpack_from('>H', cram, (bank + i) * 4 + 2)[0]) for i in range(16)]
        w, h = len(g[0]), len(g)
        im = Image.new('RGBA', (w, h))
        z = im.load()
        for y in range(h):
            for x in range(w):
                i = g[y][x]
                z[x, y] = (0, 0, 0, 0) if i == 0 else pal[i] + (255,)
        im.resize((w * 4, h * 4), Image.NEAREST).save(os.path.join(out, 'newg_%d.png' % mid))
        print('멤버 #%d %dx%d -> work/newg/newg_%d.png' % (mid, w, h, mid))

    if not write:
        print('\n미리보기만 — 넣으려면 --write')
        return
    import dve
    src = os.path.join(ROOT, 'work', 'build_chm', 'DF2_NEWG.CHM')
    if not os.path.exists(src):
        src = os.path.join(ROOT, 'work', 'jp', 'DF2_NEWG.CHM')
    d = open(src, 'rb').read()
    offs, end = dve.members(d)
    body = {i: d[o:end[o]] for i, o in enumerate(offs)}
    for mid, g in made.items():
        old = body[mid]
        col = struct.unpack_from('>H', old, 10)[0]
        body[mid] = old[:16 + col * 2] + dve.pack(g)
        print('#%d %d -> %d B (%+d)' % (mid, len(old), len(body[mid]), len(body[mid]) - len(old)))
    order = sorted(range(len(offs)), key=lambda i: (offs[i], i))
    seen, pos, newoff, blob = {}, len(offs) * 4, {}, bytearray()
    for i in order:
        if offs[i] in seen:
            newoff[i] = seen[offs[i]]; continue
        seen[offs[i]] = pos; newoff[i] = pos
        blob += body[i]; pos += len(body[i])
    res = b''.join(struct.pack('>I', newoff[i]) for i in range(len(offs))) + bytes(blob)
    os.makedirs(os.path.join(ROOT, 'work', 'build_chm'), exist_ok=True)
    open(os.path.join(ROOT, 'work', 'build_chm', 'DF2_NEWG.CHM'), 'wb').write(res)
    print('DF2_NEWG.CHM %d -> %d B / %d섹터 (원래 %d섹터)'
          % (len(d), len(res), -(-len(res) // 2048), -(-len(d) // 2048)))


if __name__ == '__main__':
    main()
