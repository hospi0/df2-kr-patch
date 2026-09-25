# -*- coding: utf-8 -*-
"""«깨끗한 빈 판»을 만든다 -> `my files/그래픽추출/깨끗한판/`

  python tools/clean_plates.py

## 왜 빈 판부터 만드나
그림 위 글자 교체는 **깨끗한 바탕을 먼저 만들어 승인받고** 글자를 얹는다.
→ [[feedback_clean_base_before_text]]

## 어떻게 지우나
이 판들은 안쪽이 **단색**이라 «글자에 쓰인 인덱스»만 바탕 인덱스로 바꾸면 끝난다.
⚠️그 인덱스가 테두리·장식에도 쓰였는지 **반드시 검사**하고 지운다.

| 판 | 크기 | 바탕 | 글자(+안티) | 글자줄 |
|---|---|---|---|---|
| 국가명판 (8장 중 1장) | 112×20 | 2 | F, E, D | y4~14 |
| 「国を選んでください」 | 128×32 | 4 | 1 | y10~20 |

## 팔레트
CRAM 은 **32비트 모드**다 — 색 하나가 4 B 이고 뒤 2 B 가 RGB555.
그리고 `CMDCOLR` 이 `0x20` 이면 실제 뱅크는 **`0x20/2 = 0x10`** 이다.
⛔16비트로 읽으면 초록으로 나온다(실기는 파랑) → [[feedback_palette_measure_dont_guess]]
"""
import os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dump_state

OUT = os.path.join(ROOT, 'my files', '그래픽추출', '깨끗한판')
STATE = os.path.join(ROOT, 'my files', '새 폴더', '버그', '그래픽', '지도.state')

# (이름, VDP1주소, 폭, 높이, CMDCOLR, 바탕index, 글자index들, 글자줄)
PLATES = [
    ('국가명판', 0x08000, 112, 20, 0x0000, 2, (13, 14, 15), (4, 14)),
    ('나라선택', 0x0C600, 128, 32, 0x0020, 4, (1,), (10, 20)),
]


def c555(x):
    return ((x & 0x1F) << 3, ((x >> 5) & 0x1F) << 3, ((x >> 10) & 0x1F) << 3)


def main():
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)
    dump_state.main(STATE)
    v = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
    cram = open(os.path.join(ROOT, 'work', 'mem', 'CRAM.bin'), 'rb').read()
    for name, A, W, H, colr, bg, ink, (ry0, ry1) in PLATES:
        bank = colr // 2
        pal = [c555(struct.unpack_from('>H', cram, (bank + i) * 4 + 2)[0]) for i in range(16)]
        px = [[((v[A + (y * W + x) // 2] >> 4) if x % 2 == 0
                else (v[A + (y * W + x) // 2] & 15)) for x in range(W)] for y in range(H)]
        stray = [(y, x) for y in range(H) for x in range(W)
                 if px[y][x] in ink and not (ry0 <= y <= ry1)]
        print('%-8s 글자색이 글자줄 밖에 있는 곳: %s' % (name, stray[:4] or '없음'))
        clean = [[bg if px[y][x] in ink else px[y][x] for x in range(W)] for y in range(H)]
        for tag, g in (('원본', px), ('빈판', clean)):
            im = Image.new('RGBA', (W, H))
            q = im.load()
            for y in range(H):
                for x in range(W):
                    i = g[y][x]
                    q[x, y] = (0, 0, 0, 0) if i == 0 else pal[i] + (255,)
            im.resize((W * 6, H * 6), Image.NEAREST).save(
                os.path.join(OUT, '%s_%s.png' % (name, tag)))
            im.save(os.path.join(OUT, '%s_%s_1x.png' % (name, tag)))
        print('   -> %s_빈판.png (%dx%d, 6배 확대 + 원본크기)' % (name, W, H))
    print('\n-> %s' % OUT)


if __name__ == '__main__':
    main()
