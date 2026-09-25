# -*- coding: utf-8 -*-
"""`VLZ2` 이미지 해제 — DF2 `BT_PTN.BIN` 은 이 이미지가 여러 장 든 다발이다

  python tools/vlz2.py list                    # 다발 안 이미지 목록
  python tools/vlz2.py at 0x5E4715             # 그 바이트를 품은 이미지 해제
  python tools/vlz2.py dump <오프셋> [출력png]

## 포맷 (Terra Phantastica 에서 규명한 것과 **완전히 같다**)
```
헤더 64 B: 'VLZ2' … [20-21]=w [22-23]=h  [32-63]=슬롯 오프셋 8개(u32 LE)
  slot0 = 0x0040  팔레트 256색
  slot1           압축 픽셀
  slot2 = 0x0340  더티타일 마스크 (MSB first, 4×4 타일당 1비트)
압축: b0==0 이면 solid 2 B (0x00, 색) = 4×4 전부 그 색
      b0!=0 이면 raw 16 B = 4×4 픽셀 팔레트 인덱스
```
⇒ 마스크가 0 인 타일은 **투명**(안 그린다).

★DF2 는 «한 파일에 여러 장»이라 `VLZ2` 매직 위치를 전부 모아 다발로 다룬다.
  ⚠️Terra 는 `.VLY` 한 파일 = 한 장이었다 → [[reference_terra_vly_graphics]]
"""
import os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
DEF = os.path.join(ROOT, 'work', 'jp', 'BT_PTN.BIN')


def images(d):
    """다발 안의 `VLZ2` 시작 오프셋 목록"""
    out, o = [], d.find(b'VLZ2')
    while o >= 0:
        if o % 2048 == 0 and struct.unpack_from('<I', d, o + 32)[0] == 0x40:
            out.append(o)
        o = d.find(b'VLZ2', o + 1)
    return out


def decode(d, base=0):
    w = struct.unpack_from('<H', d, base + 20)[0]
    h = struct.unpack_from('<H', d, base + 22)[0]
    slots = [struct.unpack_from('<I', d, base + 32 + i * 4)[0] for i in range(8)]
    tw, th = w // 4, h // 4
    total = tw * th
    mask = d[base + slots[2]: base + slots[2] + (total + 7) // 8]
    pal = d[base + slots[0]: base + slots[0] + 768]
    px = bytearray(w * h)
    a = bytearray(w * h)              # 그린 자리(불투명) 표시
    src = base + slots[1]
    solid = raw = 0
    for ti in range(total):
        if not (mask[ti // 8] & (0x80 >> (ti % 8))):
            continue
        cx, cy = (ti % tw) * 4, (ti // tw) * 4
        if d[src] == 0:
            c = d[src + 1]
            for dy in range(4):
                for dx in range(4):
                    px[(cy + dy) * w + cx + dx] = c
                    a[(cy + dy) * w + cx + dx] = 1
            src += 2; solid += 1
        else:
            for dy in range(4):
                for dx in range(4):
                    px[(cy + dy) * w + cx + dx] = d[src + dy * 4 + dx]
                    a[(cy + dy) * w + cx + dx] = 1
            src += 16; raw += 1
    return dict(w=w, h=h, px=bytes(px), alpha=bytes(a), pal=pal,
                solid=solid, raw=raw, end=src - base, slots=slots)


def png(r, path, scale=1):
    from PIL import Image
    im = Image.new('RGB', (r['w'], r['h']))
    q = im.load()
    p = r['pal']
    for y in range(r['h']):
        for x in range(r['w']):
            i = r['px'][y * r['w'] + x]
            q[x, y] = ((0, 0, 0) if not r['alpha'][y * r['w'] + x]
                       else (p[i * 3], p[i * 3 + 1], p[i * 3 + 2]))
    if scale > 1:
        im = im.resize((r['w'] * scale, r['h'] * scale), Image.NEAREST)
    im.save(path)


def main(argv):
    d = open(DEF, 'rb').read()
    im = images(d)
    if not argv or argv[0] == 'list':
        print('%s  %d B  VLZ2 %d장' % (os.path.basename(DEF), len(d), len(im)))
        for k, o in enumerate(im[:8]):
            r = decode(d, o)
            print('  #%-3d @0x%07X %4dx%-4d solid%-6d raw%-6d 끝+0x%X'
                  % (k, o, r['w'], r['h'], r['solid'], r['raw'], r['end']))
        return
    if argv[0] == 'at':
        t = int(argv[1], 0)
        cand = [o for o in im if o <= t]
        o = cand[-1]
        k = im.index(o)
        r = decode(d, o)
        print('0x%X 는 #%d @0x%X (%dx%d) 안, 그 이미지 데이터 끝 0x%X'
              % (t, k, o, r['w'], r['h'], o + r['end']))
        out = os.path.join(ROOT, 'work', 'vlz2')
        os.makedirs(out, exist_ok=True)
        png(r, os.path.join(out, 'btptn_%03d_%07X.png' % (k, o)))
        print('-> work/vlz2/btptn_%03d_%07X.png' % (k, o))


if __name__ == '__main__':
    main(sys.argv[1:])
