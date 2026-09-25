# -*- coding: utf-8 -*-
"""세이브스테이트의 **VDP1 커맨드 테이블**을 걸어 화면 스프라이트를 전부 뽑는다

  python tools/vdp1_dump.py "<...>.state" [태그]
  -> work/vdp1/<태그>/cmdNN_...png  +  목록

## 왜 이 방법인가
새턴 화면 글자의 출처는 **VRAM stride 스캔이 아니라 커맨드 테이블**로 찾는다.
「구운 그림」이면 텍스트까지 합성된 스프라이트 하나가 통째로 나온다.
→ [[feedback_reconstruct_screen_from_vdp1_commands]]

## 커맨드 (32 B)
```
0x00 CMDCTRL  b15 END / b14-12 JP / b11-8 ZP / b5-4 Dir / b3-0 COMM
0x02 CMDLINK  (링크 주소/8)
0x04 CMDPMOD  b2-0 색모드 / b6 ECD / b7 SPD
0x06 CMDCOLR  색뱅크(모드0) 또는 LUT주소/8(모드1)
0x08 CMDSRCA  캐릭터 주소/8
0x0A CMDSIZE  b13-8 가로/8 · b7-0 세로
0x0C CMDXA/YA 좌표
```
⚠️**JP=0 은 «다음 커맨드(+0x20)»** 다. 링크로 잘못 읽으면 좌표가 화면 밖인
   쓰레기 목록 수백 개가 나온다 — 그게 지문이다.
⚠️VDP1 VRAM 은 **swap16** 이다.
"""
import os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dump_state

COMM = {0: 'normal', 1: 'scaled', 2: 'distort', 3: 'distort', 4: 'poly',
        5: 'polyline', 6: 'line', 8: 'userclip', 9: 'sysclip', 10: 'localcoord'}
BPP = {0: 4, 1: 4, 2: 6, 3: 7, 4: 8, 5: 16}


def rgb555(v):
    return ((v & 0x1F) << 3, ((v >> 5) & 0x1F) << 3, ((v >> 10) & 0x1F) << 3)


def walk(v):
    """커맨드 테이블을 걸어 (주소, 필드dict) 목록"""
    out, a, seen = [], 0, set()
    while a not in seen and a + 0x20 <= len(v) and len(out) < 2048:
        seen.add(a)
        f = struct.unpack_from('>10H', v, a)
        ctrl = f[0]
        d = dict(addr=a, ctrl=ctrl, link=f[1], pmod=f[2], colr=f[3],
                 srca=f[4], size=f[5], x=f[6], y=f[7],
                 comm=ctrl & 0xF, jp=(ctrl >> 12) & 7, end=ctrl >> 15)
        out.append(d)
        if d['end'] or d['jp'] == 3:
            break
        a = (d['link'] * 8) if d['jp'] == 1 else (a + 0x20)
    return out


def sprite(v, cram, c):
    """스프라이트 픽셀 -> (인덱스 2차원, 팔레트 or None)"""
    w = ((c['size'] >> 8) & 0x3F) * 8
    h = c['size'] & 0xFF
    if not (0 < w <= 1024 and 0 < h <= 512):
        return None, None, w, h
    mode = c['pmod'] & 7
    bpp = BPP.get(mode, 4)
    base = c['srca'] * 8
    need = w * h * bpp // 8
    if base + need > len(v):
        return None, None, w, h
    px = [[0] * w for _ in range(h)]
    for y in range(h):
        row = base + y * w * bpp // 8
        for x in range(w):
            if bpp == 4:
                b = v[row + x // 2]
                px[y][x] = (b >> 4) if x % 2 == 0 else (b & 15)
            elif bpp == 16:
                px[y][x] = struct.unpack_from('>H', v, row + x * 2)[0]
            else:
                px[y][x] = v[row + x]
    pal = None
    if mode == 1:                                   # LUT (VDP1 VRAM 안)
        lo = c['colr'] * 8
        pal = [rgb555(struct.unpack_from('>H', v, lo + i * 2)[0]) for i in range(16)]
    elif mode == 0:                                 # 색뱅크 -> CRAM
        bank = c['colr'] & 0xFFF0
        pal = [rgb555(struct.unpack_from('>H', cram, ((bank + i) * 2) % len(cram))[0])
               for i in range(16)]
    elif bpp == 8:
        pal = [rgb555(struct.unpack_from('>H', cram, ((c['colr'] + i) * 2) % len(cram))[0])
               for i in range(256)]
    return px, pal, w, h


def main(state, tag=None):
    from PIL import Image
    tag = tag or os.path.splitext(os.path.basename(state))[0]
    dump_state.main(state)
    v = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
    cram = open(os.path.join(ROOT, 'work', 'mem', 'CRAM.bin'), 'rb').read()
    out = os.path.join(ROOT, 'work', 'vdp1', tag)
    os.makedirs(out, exist_ok=True)
    cmds = walk(v)
    print('커맨드 %d개' % len(cmds))
    for k, c in enumerate(cmds):
        nm = COMM.get(c['comm'], '?%X' % c['comm'])
        if c['comm'] not in (0, 1, 2, 3):
            print('%3d @%05X %-10s' % (k, c['addr'], nm))
            continue
        px, pal, w, h = sprite(v, cram, c)
        line = ('%3d @%05X %-8s %4dx%-4d src=0x%05X mode=%d colr=%04X (%d,%d)'
                % (k, c['addr'], nm, w, h, c['srca'] * 8, c['pmod'] & 7, c['colr'],
                   c['x'] & 0x3FF, c['y'] & 0x3FF))
        if px is None:
            print(line + '  ★못 읽음'); continue
        im = Image.new('RGB', (w, h))
        q = im.load()
        for y in range(h):
            for x in range(w):
                i = px[y][x]
                q[x, y] = rgb555(i) if pal is None else pal[i % len(pal)]
                if i == 0:
                    q[x, y] = (0, 0, 0)
        f = 'cmd%02d_%dx%d_%05X.png' % (k, w, h, c['srca'] * 8)
        im.save(os.path.join(out, f))
        print(line + '  -> ' + f)
    print('\n-> %s' % out)


if __name__ == '__main__':
    main(*sys.argv[1:3])
