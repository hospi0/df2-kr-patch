# -*- coding: utf-8 -*-
"""**8×8 반각 폰트** — `/0.BIN` 안에 있다. 여기에 한글을 넣는다.

  python tools/font8.py        # 배치 검산

## 어떻게 찾았나 (★재사용 가치)
`SATURN.F12` 의 반각(8×12) 칸을 한글로 덮어도 **징병 화면이 안 바뀌었다**.
RAM 을 뒤져도 원본 글리프가 없어서, **VDP1 스프라이트를 직접 렌더**해
화면 글자 픽셀을 8×8 비트맵으로 떠냈다(`ム`=`00 10 10 20 28 44 5C E2`).
그걸 ISO 전체에서 찾으니 **`/0.BIN` 한 곳**이 나왔다.
→ [[feedback_reconstruct_screen_from_vdp1_commands]] · [[feedback_verify_which_asset_the_screen_uses]]

## 배치 (검산 완료)
```
/0.BIN @10570 부터 8바이트/글자, 코드 0x20~0xDF **연속**(구멍 없음), 192글자
   space(0x20)@10570  '0'(0x30)@10698  'A'(0x41)@10834
   ｱ(0xB1)@11730  ﾃ(0xC3)@11874  ﾑ(0xD1)@11986  ﾞ(0xDE)@12090
```
⚠️`SATURN.F12` 의 반각 160칸과는 **다른 폰트**다. 배열도 다르다
  (`SATURN.F12` 는 `0x20~0x7F`+`0xA0~0xDF` 로 0x80~0x9F 가 구멍인데, 여기는 연속).

## 글리프
8×8 이라 12px 한글은 뭉갠다 → **Galmuri7**(7×7)을 `cell=8, shift_y=-1` 로 쓴다.
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdf

FILE = '/0.BIN'
BASE = 10570                 # 코드 0x20 의 자리
CODE0, CODE1 = 0x20, 0xDF
BPG = 8
BDF7 = r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri7.bdf'
CELL, SHIFT_Y = 8, -1


def offset(code):
    return BASE + (code - CODE0) * BPG


def render(ch, g=None, meta=None):
    """한글 한 자 -> 8바이트 (없으면 None)"""
    if g is None:
        g, meta = bdf.load(BDF7)
    e = ord(ch)
    if e not in g:
        return None
    px = bdf.render(g[e], meta['ascent'], cell=CELL, shift_y=SHIFT_Y)
    return bytes(sum(1 << (7 - x) for x in range(8) if px[y][x]) for y in range(8))


def apply(data, halfmap):
    """`/0.BIN` 바이트(bytearray)에 한글 글리프를 써넣는다 -> 넣은 개수"""
    g, meta = bdf.load(BDF7)
    n = 0
    for ch, e in halfmap.items():
        r = render(ch, g, meta)
        if r is None:
            continue
        o = offset(e['code'])
        data[o:o + BPG] = r
        n += 1
    return n


def main():
    d = open(os.path.join(ROOT, 'work', 'jp', '0.BIN'), 'rb').read()
    for c, t in ((0x20, 'space'), (0x30, '0'), (0x41, 'A'), (0xB1, 'ｱ'),
                 (0xC3, 'ﾃ'), (0xD1, 'ﾑ'), (0xDE, 'ﾞ')):
        o = offset(c)
        print('0x%02X %-6s @%-6d %s' % (c, t, o, d[o:o + BPG].hex(' ')))
    import halfwidth as H
    hm = H.load()
    g, meta = bdf.load(BDF7)
    miss = [c for c in hm if render(c, g, meta) is None]
    print('\n한글 %d자 / Galmuri7 에 없는 글자 %s' % (len(hm), miss or '없음'))


if __name__ == '__main__':
    main()
