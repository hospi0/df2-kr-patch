# -*- coding: utf-8 -*-
"""전투 돌입 메뉴(`DF2_SPEE.CHM` #7, 64×256)를 한글로 굽는다

  python tools/build_spee.py            # 미리보기 (work/spee/)
  python tools/build_spee.py --write    # `work/build_chm/DF2_SPEE.CHM` 에 반영

## 찾은 경위
전투 돌입 화면이 적재하는 파일을 전수 대조(`tools/which_files.py`)해서
`TA_GRAPH.BIN`·`SPE_MAIN.BIN`·`DF2_SPEE.CHM`·`YO_WIN.CHM` 넷으로 좁혔고,
그중 64폭 멤버가 `DF2_SPEE.CHM #7`(64×256) 하나뿐이었다.
VDP1 `0x6E550` 부터 64×256 으로 뜨니 한 멤버에 다 들어 있다.

★★시작점은 `0x6D550` 이다 — 64×64 블록 **4개**가 세로로 쌓여 있다.
  ⛔`0x6E550`(出陣 이 보이는 자리)에서 뜨면 **두 블록 늦게** 잡아 뒷부분에
    남의 데이터를 굽게 된다. 실기에서 메뉴가 통째로 깨지고 크래시했다(2026-08-24).
    VRAM 에 같은 그림이 **두 벌** 보여서 착각하기 쉽다.
```
row   0~ 63  VS 로고 (건드리지 않음)
row  64~127  戦闘(y76) / 退却(y100)
row 128~191  出陣(y132) / 情報(y152) / 退却(y172)
row 192~255  はい(y204) / いいえ(y228)
```

## 글자 모양 (실측)
★★그라데이션은 세로가 아니라 **대각선**이다 — 색이 `d = x + y` 로 정해진다.
  (밝은 하이라이트 띠가 «오른쪽 위 → 왼쪽 아래»로 비스듬히 흐른다)
  **글자마다** 그 글자의 왼쪽 위를 원점으로 잰다. 낱말 통째로 재면 흐려진다.
```
d = x + 2*y  (상자 왼쪽 위가 원점)
d <= 24 -> 15(분홍)   d 25~40 -> 14(올리브 하이라이트)
d 41~54 -> 13         d >= 55 -> 12
★★원점은 **낱말 상자 전체**의 왼쪽 위다 — 글자마다 재면 하이라이트가 «글자당 하나»씩
  생겨 두 줄로 보인다. 원본은 **두 글자를 관통하는 한 줄**이다 (2026-08-24 사용자 지적)
⚠️띠가 좁으면 점처럼 흩어진다. 9칸쯤은 되어야 한 줄로 읽힌다.
```
그 오른쪽·아래로 **2 px 그림자** B(11).
⚠️그림자가 다음 줄 칸을 침범하지 않게 상자 높이를 지킬 것(칸 간격이 4 px 뿐이다).
"""
import os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dve, dump_state

STATE = os.path.join(ROOT, 'my files', '새 폴더', '버그', '그래픽', '전투.state')
VADDR, W, H = 0x6D550, 64, 256
MEMBER = 7
SHADOW = 11
def grad(d):
    """대각선 그라데이션 — `d = x + 2*y` (상자 전체 기준)

    ★기울기를 **눕혀야** 한다. `x + y`(45도)로 하면 띠가 가파르게 서서
      두 번째 글자 오른쪽 위까지 못 간다. 상자가 36×17 로 납작하니
      «왼쪽 아래 -> 오른쪽 위»를 잇는 대각선은 `y` 에 2배 가중이 맞다.
    """
    return 15 if d <= 24 else 14 if d <= 40 else 13 if d <= 54 else 12
MJ = 'C:/claude/utils/font/nanum-myeongjo/NanumMyeongjoExtraBold.ttf'

# (글자, x, y, 상자폭, 상자높이)
WORDS = [('전투', 23, 76, 36, 17), ('퇴각', 23, 100, 36, 17),
         ('출진', 23, 132, 36, 17), ('정보', 23, 152, 36, 17), ('퇴각', 23, 172, 36, 17),
         ('예', 22, 204, 38, 17), ('아니오', 23, 228, 37, 17)]


def mask(text, bw, bh):
    """`bw`×`bh` 상자에 맞춘 1bpp 마스크 — 자연폭이 넘치면 가로로 눌러 넣는다"""
    from PIL import Image, ImageDraw, ImageFont
    S = 4
    fo = ImageFont.truetype(MJ, bh * S)
    im = Image.new('L', (bw * S * 3, bh * S * 3), 0)
    ImageDraw.Draw(im).text((10, 0), text, 255, font=fo)
    bb = im.getbbox()
    im = im.crop(bb)
    tw = min(bw, max(1, round(im.width * bh / im.height)))
    im = im.resize((tw * S, bh * S), Image.LANCZOS).resize((tw, bh), Image.LANCZOS)
    p = im.load()
    m = [[1 if p[x, y] > 100 else 0 for x in range(tw)] for y in range(bh)]
    return tw, m


def build():
    v = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
    g = [[((v[VADDR + (y * W + x) // 2] >> 4) if x % 2 == 0
           else (v[VADDR + (y * W + x) // 2] & 15)) for x in range(W)] for y in range(H)]
    for s, bx, by, bw, bh in WORDS:                    # 원문 지우기
        for y in range(by - 1, by + bh + 3):
            for x in range(bx - 2, bx + bw + 3):
                if 0 <= y < H and 0 <= x < W:
                    g[y][x] = 0
    for s, bx, by, bw, bh in WORDS:
        # ★글자를 **하나씩** 찍는다 — 그라데이션 원점이 글자마다 다르다
        cw = bw // len(s)
        cells = []
        for k, ch in enumerate(s):
            tw, m = mask(ch, cw, bh)
            cells.append((bx + k * cw + (cw - tw) // 2, tw, m))
        for ox, tw, m in cells:                        # 그림자 먼저
            for y in range(bh):
                for x in range(tw):
                    if m[y][x]:
                        X, Y = ox + x + 2, by + y + 2
                        if 0 <= X < W and 0 <= Y < H and g[Y][X] == 0:
                            g[Y][X] = SHADOW
        for ox, tw, m in cells:                        # 획
            for y in range(bh):
                for x in range(tw):
                    if m[y][x]:
                        X, Y = ox + x, by + y
                        if 0 <= X < W and 0 <= Y < H:
                            g[Y][X] = grad((X - bx) + 2 * (Y - by))
    return g


def main():
    from PIL import Image
    write = '--write' in sys.argv
    dump_state.main(STATE)
    g = build()
    cram = open(os.path.join(ROOT, 'work', 'mem', 'CRAM.bin'), 'rb').read()

    def c(x):
        return ((x & 0x1F) << 3, ((x >> 5) & 0x1F) << 3, ((x >> 10) & 0x1F) << 3)
    pal = [c(struct.unpack_from('>H', cram, (0x0370 // 2 + i) * 4 + 2)[0]) for i in range(16)]
    out = os.path.join(ROOT, 'work', 'spee')
    os.makedirs(out, exist_ok=True)
    im = Image.new('RGB', (W, H))
    q = im.load()
    for y in range(H):
        for x in range(W):
            q[x, y] = (0, 0, 0) if g[y][x] == 0 else pal[g[y][x]]
    im.resize((W * 4, 128 * 4), Image.NEAREST).save(os.path.join(out, 'spee7_kr.png'))
    print('미리보기 -> work/spee/spee7_kr.png')
    if not write:
        print('넣으려면 --write')
        return
    src = os.path.join(ROOT, 'work', 'build_chm', 'DF2_SPEE.CHM')
    if not os.path.exists(src):
        src = os.path.join(ROOT, 'work', 'jp', 'DF2_SPEE.CHM')
    d = open(src, 'rb').read()
    offs, end = dve.members(d)
    # ★★멤버를 «밀면» 안 된다 — **파일 끝에 덧붙이고 오프셋만 바꾼다**.
    #   뒤 멤버(#8~#16)를 밀었더니 VS 화면 다음에서 크래시했다(2026-08-24 실기).
    #   게임이 일부 멤버를 «고정 오프셋»으로 잡는 것으로 보인다.
    #   ⇒ 영문패치도 정확히 이 방식이다: JP `#7 @0x00DE28` -> EN `@0x011310`(옛 파일 끝),
    #     본문 8,496 B 를 꼬리에 덧붙이고 **오프셋표 한 칸만** 고쳤다(다른 바이트 6개).
    oldm = d[offs[MEMBER]:end[offs[MEMBER]]]
    col = struct.unpack_from('>H', oldm, 10)[0]
    newm = oldm[:16 + col * 2] + dve.pack(g)
    print('#%d %d -> %d B (%+d) — 꼬리 0x%X 에 덧붙임'
          % (MEMBER, len(oldm), len(newm), len(newm) - len(oldm), len(d)))
    tbl = bytearray(d[:len(offs) * 4])
    struct.pack_into('>I', tbl, MEMBER * 4, len(d))
    res = bytes(tbl) + d[len(offs) * 4:] + newm
    open(os.path.join(ROOT, 'work', 'build_chm', 'DF2_SPEE.CHM'), 'wb').write(res)
    print('DF2_SPEE.CHM %d -> %d B / %d섹터' % (len(d), len(res), -(-len(res) // 2048)))


if __name__ == '__main__':
    main()
