# -*- coding: utf-8 -*-
"""`.EVE` 대사의 **화자**를 뽑는다 -> `work/eve_speaker.json`

  python tools/speaker.py                    # 화자 통계
  python tools/speaker.py --rep 1 언니 누나   # 화자 1(에벨스) 대사에서 낱말 바꾸기 (미리보기)
  python tools/speaker.py --rep 1 언니 누나 --write

## 화자 지정 (실측)
문자열 시작 마커(`0x85`) 앞에 **`84 10 <rec>`** 가 온다. `<rec>` 는 `DF.BIN` 레코드 번호다.
```
84 10 01 00 00 85 …   -> rec 1  = 에벨스
84 10 3F 00 00 85 …   -> rec 63
```
바로 앞에 없으면 **그 파일에서 마지막으로 나온 화자**를 이어받는다(연속 대사).

⚠️`DF.BIN` rec 번호는 `tools/tr_names.py` 의 키와 같다.
"""
import io, json, os, re, sys, glob, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'eve_speaker.json')
MARK = bytes([0x84, 0x10])


def build():
    """{id: 화자 rec} — 화자를 못 찾은 문자열은 빠진다"""
    rows = json.load(io.open(os.path.join(ROOT, 'work', 'eve_text.json'), encoding='utf-8'))
    per = collections.defaultdict(list)
    for r in rows:
        per[r['file']].append(r)
    out = {}
    for f, rs in per.items():
        d = open(os.path.join(ROOT, 'work', 'jp', f.lstrip('/')), 'rb').read()
        # 파일 안의 화자 지정 위치를 모두 모은다
        marks = []
        i = d.find(MARK)
        while i >= 0:
            marks.append((i, d[i + 2]))
            i = d.find(MARK, i + 1)
        rs.sort(key=lambda r: r['off'])
        mi = 0
        cur = None
        for r in rs:
            while mi < len(marks) and marks[mi][0] < r['off']:
                cur = marks[mi][1]; mi += 1
            if cur is not None:
                out['%s#%d' % (f, r['idx'])] = cur
    return out


def main(argv):
    m = build()
    json.dump(m, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if '--rep' not in argv:
        c = collections.Counter(m.values())
        import tr_names
        print('화자를 아는 대사 %d개 / 화자 %d명' % (len(m), len(c)))
        for rec, n in c.most_common(12):
            print('   rec %-4d %-10s %5d개' % (rec, tr_names.NAMES.get(rec, '?'), n))
        print('-> %s' % OUT)
        return
    k = argv.index('--rep')
    rec, a, b = int(argv[k + 1]), argv[k + 2], argv[k + 3]
    write = '--write' in argv
    n = 0
    show = []
    for p in sorted(glob.glob(os.path.join(SRC, '**', '*.tsv'), recursive=True)):
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if c[0] and c[5] and m.get(c[0]) == rec and a in c[5]:
                if len(show) < 10:
                    show.append((c[0], c[5][:44]))
                c[5] = c[5].replace(a, b); hit = True; n += 1
                out.append('\t'.join(c) + '\n'); continue
            out.append(l)
        if write and hit:
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    import tr_names
    print('화자 rec %d(%s) 대사에서 %r -> %r : %d행'
          % (rec, tr_names.NAMES.get(rec, '?'), a, b, n))
    for i, s in show:
        print('   %-24s %s' % (i, s))
    print('\n%s' % ('★반영했다' if write else '미리보기 — 반영하려면 --write'))


if __name__ == '__main__':
    main(sys.argv[1:])
