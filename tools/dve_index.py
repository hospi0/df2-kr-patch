# -*- coding: utf-8 -*-
"""디스크 **전체 파일**의 `DVE ` 멤버를 색인한다 -> `work/dve_index.json`

  python tools/dve_index.py              # 색인 만들기
  python tools/dve_index.py 128 192      # 그 크기 멤버 찾기

## 왜
화면 글자가 «구운 그림»이면 VDP1 스프라이트의 **가로×세로**가 그대로 원본 멤버 크기다.
그래서 크기만으로 출처 파일을 좁힐 수 있다. 확증은 **VRAM 인접**으로 한다 —
한 파일에서 연속으로 풀린 멤버들은 VDP1 VRAM 에도 «크기만큼 붙어서» 올라간다.
(내정 오른쪽 창 128×192 = `0x13E40`, 바로 뒤 `0x16E40` 부터 버튼 11개가 `0x900` 간격)

⚠️`DVE ` 코덱 자체는 미규명이다(→ `docs/survey.md` §6). 여기서는 **어디에 있는지**만 찾는다.
"""
import io, json, os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
USER = os.path.join(ROOT, 'work', 'jp_track1_user.bin')
OUT = os.path.join(ROOT, 'work', 'dve_index.json')


def build():
    d = open(USER, 'rb').read()
    files = json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))
    out = []
    for nm, lba, size in files:
        blob = d[lba * 2048: lba * 2048 + size]
        o = blob.find(b'DVE ')
        while o >= 0:
            try:
                w, h, f3, col = struct.unpack_from('>4H', blob, o + 4)
                tail = struct.unpack_from('>2H', blob, o + 12)
                if 0 < w <= 1024 and 0 < h <= 1024 and col in (16, 64, 256) and tail == (2, 1):
                    out.append(dict(file=nm, off=o, w=w, h=h, colors=col))
            except Exception:
                pass
            o = blob.find(b'DVE ', o + 1)
    json.dump(out, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('%d개 멤버 / %d개 파일 -> %s' % (out and len(out) or 0,
                                     len({r['file'] for r in out}), OUT))
    return out


def main(argv):
    if os.path.exists(OUT) and argv:
        idx = json.load(io.open(OUT, encoding='utf-8'))
    else:
        idx = build()
    if len(argv) >= 2:
        w, h = int(argv[0]), int(argv[1])
        hit = [r for r in idx if r['w'] == w and r['h'] == h]
        print('%dx%d -> %d개' % (w, h, len(hit)))
        for r in hit:
            print('   %-18s @0x%06X 색%d' % (r['file'], r['off'], r['colors']))


if __name__ == '__main__':
    main(sys.argv[1:])
