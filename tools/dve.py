# -*- coding: utf-8 -*-
"""`DVE ` 멤버 읽기/쓰기 — **리터럴 스트림만** 다룬다

  python tools/dve.py <파일.CHM> [멤버번호]     # 목록 / 한 멤버 PNG

## 리터럴 스트림
```
[옵코드][데이터 …] 반복.  길이 = 옵코드를 **짝수로 올림**한 값
   0x20(32) -> 32 B   ·   0x3F(63) -> 64 B
```
⛔`0x40` 이상을 쓰면 리터럴이 아닌 다른 명령으로 읽혀 화면이 깨진다
  (2026-08-24 실기: 내정 오른쪽 창이 세로 줄무늬가 됨).
⇒ 한 줄이 64 B 를 넘으면 **32 B 씩 쪼개서** 내보낸다(영문패치가 그렇게 한다).

## 원본(일본판)은 못 푼다
일본판 멤버는 압축돼 있고 코덱이 미규명이다(→ `docs/survey.md` §6).
대신 **영문패치 멤버가 전부 리터럴**이라 그대로 읽힌다 — 밑그림은 거기서 얻는다.
"""
import os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def members(d):
    cnt = struct.unpack('>I', d[:4])[0] // 4
    offs = [struct.unpack('>I', d[i * 4:i * 4 + 4])[0] for i in range(cnt)]
    uniq = sorted(set(offs))
    end = {o: e for o, e in zip(uniq, uniq[1:] + [len(d)])}
    return offs, end


def head(m):
    w, h, f3, col = struct.unpack('>4H', m[4:12])
    return w, h, col


def unpack(m):
    """리터럴 멤버 -> (w, h, 팔레트[RGB], 인덱스 2차원) / 리터럴이 아니면 None"""
    if m[:4] != b'DVE ':
        return None
    w, h, col = head(m)
    pal = [struct.unpack_from('>H', m, 16 + i * 2)[0] for i in range(col)]
    b = m[16 + col * 2:]
    rb = w // 2
    nop = -(-rb // 32)
    stride = nop + rb
    if len(b) != h * stride:
        return None
    data = b''.join(b[y * stride + nop:(y + 1) * stride] for y in range(h))
    px = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            v = data[(y * w + x) // 2]
            px[y][x] = (v >> 4) if x % 2 == 0 else (v & 15)
    return w, h, [(((c >> 0) & 0x1F) << 3, ((c >> 5) & 0x1F) << 3,
                   ((c >> 10) & 0x1F) << 3) for c in pal], px


def pack(px, run=32):
    """인덱스 2차원 -> 리터럴 스트림

    ★★형식은 «줄마다 [옵코드 N개][그 줄 데이터 전부]» 다 — 옵코드가 **앞에 몰려 있다**.
      N = ceil(줄바이트 / 32), 옵코드는 전부 `0x20`(32). 마지막 런이 32 B 미만이어도
      `0x20` 을 쓴다(디코더가 줄 끝에서 자른다). 영문패치가 정확히 그렇게 한다.
        176 px -> 88 B -> `20 20 20` + 88 B  (한 줄 91 B)
        128 px -> 64 B -> `20 20`    + 64 B  (66 B)
        112 px -> 56 B -> `20 20`    + 56 B  (58 B)
      ⛔옵코드와 데이터를 «번갈아» 넣으면 안 된다 — 그건 다른 해석이라 화면이 깨진다.
      ⚠️단, 줄이 32 B 이하(64 px 이하)면 옵코드 하나뿐이라 둘이 같은 모양이 된다.
    """
    out = bytearray()
    for row in px:
        r = bytearray()
        for x in range(0, len(row), 2):
            r.append((row[x] << 4) | row[x + 1])
        n = -(-len(r) // run)
        out += bytes([run]) * n
        out += r
    return bytes(out)


def png(w, h, pal, px, path, scale=3):
    from PIL import Image
    im = Image.new('RGB', (w, h))
    q = im.load()
    for y in range(h):
        for x in range(w):
            q[x, y] = pal[px[y][x]] if px[y][x] < len(pal) else (255, 0, 255)
    im.resize((w * scale, h * scale), Image.NEAREST).save(path)


def main(argv):
    d = open(argv[0], 'rb').read()
    offs, end = members(d)
    if len(argv) < 2:
        for i, o in enumerate(offs):
            m = d[o:end[o]]
            if m[:4] != b'DVE ':
                continue
            w, h, col = head(m)
            r = unpack(m)
            print('#%-3d @0x%06X %4dx%-4d 색%-4d %7dB  %s'
                  % (i, o, w, h, col, len(m), '리터럴 OK' if r else '압축(못 품)'))
        return
    i = int(argv[1])
    m = d[offs[i]:end[offs[i]]]
    r = unpack(m)
    if not r:
        print('#%d 는 리터럴이 아니다' % i); return
    w, h, pal, px = r
    out = os.path.join(ROOT, 'work', 'dve_out')
    os.makedirs(out, exist_ok=True)
    p = os.path.join(out, '%s_%d.png' % (os.path.basename(argv[0]).split('.')[0], i))
    png(w, h, pal, px, p)
    print('#%d %dx%d -> %s' % (i, w, h, p))


if __name__ == '__main__':
    main(sys.argv[1:])
