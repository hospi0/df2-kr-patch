# -*- coding: utf-8 -*-
"""내정 오른쪽 창(`DF2_NWIN.CHM` 128×192)의 «구운 일본어 라벨»을 한글로 바꾼다

  python tools/build_naiwin.py            # 미리보기 PNG 만 (work/dve3/)
  python tools/build_naiwin.py --write    # `work/build_chm/DF2_NWIN.CHM` 에 반영

## 밑그림을 어디서 얻나
`DVE ` 코덱이 미규명이라 원본 멤버를 못 푼다. 대신 **실기 스테이트의 VDP1 VRAM**
에서 «게임이 실제로 그려 놓은 그 창»을 그대로 가져온다 (`내정.state` @0x13E40).
⚠️그 버퍼에는 **런타임 글자**(나라 이름·군주 이름·숫자)까지 찍혀 있다. 그대로 두면
   게임이 그 위에 또 그려 **겹쳐 보인다** → 글자 칸을 전부 지우고 라벨만 다시 넣는다.

## 칸 배치 (12×12 고정, 실측)
| 라벨 | x | y | 자수 |
|---|---|---|---|
| 君主 → 군주      |   4 |  23 | 2 |
| 副官 → 부관      |   4 |  39 | 2 |
| 総武将数 → 총무장수 |  64 |  60 | 4 |
| 人 → 명          | 111 |  74 | 1 |
| 総城数 → 총성수   |  64 |  88 | 3 |
| 城 → 성          | 111 | 102 | 1 |
| 負傷者数 → 부상자수 |   4 | 129 | 4 |
| 人 → 명          | 111 | 129 | 1 |
| 総戦闘数 → 총전투수 |   4 | 143 | 4 |
| 総勝利数 → 총승리수 |   4 | 157 | 4 |
| 総敗北数 → 총패배수 |   4 | 171 | 4 |
| 回 → 회          | 110 | 143/157/171 | 1 |

배경 = 인덱스 2, 글자 = 인덱스 15 (실측 히스토그램).
⛔`y0~2`(테두리 윗줄)와 `y17`(제목 밑줄)의 15 는 **테두리**다 — 지우면 안 된다.
"""
import io, json, os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W, H, VADDR = 128, 192, 0x13E40
BG, INK = 2, 15
MEMBER = 18                      # DF2_NWIN.CHM 멤버 번호 (@0x0066CC)

# 글자가 있는 줄 (이 안의 INK 만 지운다)
TEXT_ROWS = [(4, 14), (23, 33), (39, 49), (60, 70), (74, 84), (88, 98),
             (102, 112), (129, 139), (143, 153), (157, 167), (171, 181)]

# ★«구운 것»만 넣는다. 아래는 **텍스트**라 게임이 알아서 한글로 그린다 —
#   여기 넣으면 이중으로 겹친다 (2026-08-24 사용자 지적)
#     君主：%s -> 군주: %s   (/NAI_MAIN.BIN@31992)
#     %3d人 %4d人 -> %3d명 %4d명   (@32848 @32880)
#     %4d回 -> %4d회 (@32888) · %2d/45個 -> %2d/45개 (@32868)
#   ⇒ `副官` 은 디스크 전체(528 MB)에 SJIS 로 **없다** = 구운 그림이 맞다
#   ⇒ `君主` 는 `/NAI_MAIN.BIN@31992 君主：%s` 텍스트가 «따로» 있는데도 이 창에선
#      일본어로 나온다(2026-08-24 실기) = **이 창 것은 구운 그림**. 그 텍스트는 다른 창용.
LABELS = [(4, 23, '군주'), (4, 39, '부관'),
          (64, 60, '총무장수'),
          (64, 88, '총성수'),
          (4, 129, '부상자수'),
          (4, 143, '총전투수'),
          (4, 157, '총승리수'),
          (4, 171, '총패배수')]


def glyph(f, cm, ch):
    """`SATURN.F12` 전각 12×12 1bpp -> 12줄 × 12비트"""
    i = cm[ch]['idx']
    b = f[160 * 12 + i * 18: 160 * 12 + i * 18 + 18]
    bits = ''.join(format(x, '08b') for x in b)
    return [bits[y * 12:(y + 1) * 12] for y in range(12)]


def build():
    v = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
    px = [[((v[VADDR + (y * W + x) // 2] >> 4) if x % 2 == 0
            else (v[VADDR + (y * W + x) // 2] & 15)) for x in range(W)] for y in range(H)]
    for a, b in TEXT_ROWS:                        # 글자 칸 비우기
        for y in range(a, b + 1):
            for x in range(4, W - 4):
                # ★`君主：`·`副官：` 의 콜론 자리(x28~37)는 남긴다 — 구운 것인지
                #   그리는 것인지 불분명하다. 남겨 두면 어느 쪽이든 맞다
                #   (텍스트면 게임이 같은 자리에 같은 걸 덧그린다)
                if 23 <= y <= 49 and 28 <= x <= 37:
                    continue
                if px[y][x] == INK:
                    px[y][x] = BG
    f = open(os.path.join(ROOT, 'work', 'build', 'SATURN.F12'), 'rb').read()
    cm = json.load(io.open(os.path.join(ROOT, 'work', 'build', 'charmap.json'), encoding='utf-8'))
    for x0, y0, s in LABELS:
        for k, ch in enumerate(s):
            g = glyph(f, cm, ch)
            for dy in range(12):
                for dx in range(12):
                    if g[dy][dx] == '1':
                        X, Y = x0 + k * 12 + dx, y0 - 1 + dy
                        if 0 <= X < W and 0 <= Y < H:
                            px[Y][X] = INK
    return px


def encode(px):
    """리터럴 `DVE ` 스트림 — 한 줄 = [옵코드][그 줄 4bpp]

    ★★옵코드는 «바이트 수 - 1»이다. 64 B 줄이면 **0x3F**.
      ⛔`0x40` 을 쓰면 화면이 세로 줄무늬로 깨진다 (2026-08-24 실기).
        0x40 은 비트6 이 서서 «리터럴이 아닌 다른 명령»으로 읽히는 듯하다.
      영문패치가 같은 멤버(#18 128x192)에 **`0x3F` + 64 B 를 192줄** 넣었고,
      그걸 `count = 옵코드+1` 로 풀면 12,288 B(=128×192/2)가 정확히 나온다.
      ⚠️버튼(64 px = 32 B 줄)은 옵코드 `0x20`(=32) 로도 잘 돈다 → 디코더가
        길이를 **짝수로 올림**하는 것으로 보인다(63->64, 32->32). 그래서 둘 다 맞다.
    """
    out = bytearray()
    for row in px:
        r = bytearray()
        for x in range(0, W, 2):
            r.append((row[x] << 4) | row[x + 1])
        out.append(len(r) - 1); out += r
    return bytes(out)


def main():
    write = '--write' in sys.argv
    px = build()
    from PIL import Image
    os.makedirs(os.path.join(ROOT, 'work', 'dve3'), exist_ok=True)
    VIS = [(0, 0, 0), (255, 255, 255), (40, 40, 90), (140, 110, 60), (200, 170, 90),
           (120, 90, 40), (230, 200, 120), (255, 230, 150), (0, 220, 220), (150, 150, 150),
           (120, 60, 20), (60, 120, 60), (20, 20, 160), (200, 200, 120), (100, 0, 100),
           (255, 255, 210)]
    im = Image.new('RGB', (W, H))
    q = im.load()
    for y in range(H):
        for x in range(W):
            q[x, y] = VIS[px[y][x]]
    im.resize((W * 3, H * 3), Image.NEAREST).save(
        os.path.join(ROOT, 'work', 'dve3', 'naiwin_kr.png'))
    body = encode(px)
    print('리터럴 본문 %d B' % len(body))

    src = os.path.join(ROOT, 'work', 'build_chm', 'DF2_NWIN.CHM')
    if not os.path.exists(src):
        src = os.path.join(ROOT, 'work', 'jp', 'DF2_NWIN.CHM')
    d = open(src, 'rb').read()
    cnt = struct.unpack('>I', d[:4])[0] // 4
    offs = [struct.unpack('>I', d[i * 4:i * 4 + 4])[0] for i in range(cnt)]
    uniq = sorted(set(offs))
    end = {o: e for o, e in zip(uniq, uniq[1:] + [len(d)])}
    old = d[offs[MEMBER]:end[offs[MEMBER]]]
    w, h, f3, col = struct.unpack('>4H', old[4:12])
    assert (w, h) == (W, H), (w, h)
    new = old[:16] + old[16:16 + col * 2] + body
    print('멤버 #%d %dx%d 색%d  %d -> %d B (%+d)' % (MEMBER, w, h, col, len(old), len(new),
                                                  len(new) - len(old)))
    if not write:
        print('\n미리보기만 — 넣으려면 --write')
        return
    body_map = {i: d[o:end[o]] for i, o in zip(range(cnt), offs)}
    body_map[MEMBER] = new
    order = sorted(range(cnt), key=lambda i: (offs[i], i))
    seen, pos, newoff, out = {}, cnt * 4, {}, bytearray()
    for i in order:
        if offs[i] in seen:
            newoff[i] = seen[offs[i]]; continue
        seen[offs[i]] = pos; newoff[i] = pos
        out += body_map[i]; pos += len(body_map[i])
    blob = b''.join(struct.pack('>I', newoff[i]) for i in range(cnt)) + bytes(out)
    open(os.path.join(ROOT, 'work', 'build_chm', 'DF2_NWIN.CHM'), 'wb').write(blob)
    print('DF2_NWIN.CHM %d -> %d B / %d섹터'
          % (len(d), len(blob), -(-len(blob) // 2048)))


if __name__ == '__main__':
    main()
