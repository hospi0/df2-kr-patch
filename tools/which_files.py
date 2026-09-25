# -*- coding: utf-8 -*-
"""스테이트 RAM 에 **어떤 디스크 파일이 올라와 있는지** 전수 대조한다

  python tools/which_files.py <...>.state

## 왜
「이 화면 그림이 어느 파일에서 오나」를 좁히는 가장 싼 방법이다.
파일마다 «잡음이 아닌» 48 B 표본을 여러 곳에서 뽑아 RAM 에서 찾는다.
⚠️Work RAM 은 **swap16** 이다. VDP1 VRAM 도 마찬가지.
⚠️적재됐다고 그 화면이 그걸 쓴다는 뜻은 아니다 — 후보를 줄이는 용도다
   → [[feedback_verify_which_asset_the_screen_uses]]
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dump_state


def probes(d, n=6, ln=48):
    """잡음 아닌 표본 n 개 — 0 이 많거나 같은 값 반복인 구간은 버린다"""
    out, step = [], max(ln, len(d) // (n * 4 or 1))
    o = 0
    while o + ln <= len(d) and len(out) < n:
        s = d[o:o + ln]
        if s.count(0) < ln // 3 and len(set(s)) > 12:
            out.append((o, s))
            o += step * 3
        else:
            o += step
    return out


def main(state):
    dump_state.main(state)
    mem = {}
    for nm, f in (('LWRAM', 'WorkRAML_swap.bin'), ('HWRAM', 'WorkRAMH_swap.bin'),
                  ('VDP1', 'VDP1_VRAM_swap.bin'), ('VDP2', 'VDP2_VRAM.bin')):
        mem[nm] = open(os.path.join(ROOT, 'work', 'mem', f), 'rb').read()
    files = json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))
    disc = open(os.path.join(ROOT, 'work', 'jp_track1_user.bin'), 'rb').read()
    print('\n적재된 파일:')
    for nm, lba, size in files:
        if size < 512:
            continue
        blob = disc[lba * 2048: lba * 2048 + size]
        hit = []
        for off, s in probes(blob):
            for mn, md in mem.items():
                o = md.find(s)
                if o >= 0:
                    hit.append('%s@0x%X(파일+0x%X)' % (mn, o, off))
                    break
        if hit:
            print('  %-18s %8d B  %d/%d 표본  %s'
                  % (nm, size, len(hit), 6, ' '.join(hit[:3])))


if __name__ == '__main__':
    main(sys.argv[1])
