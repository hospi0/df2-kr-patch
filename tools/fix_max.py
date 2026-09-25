# -*- coding: utf-8 -*-
"""실행 파일 문자열의 `max` 를 **실제 길이(첫 `0x00` 까지)** 로 바로잡는다.

  python tools/fix_max.py [--write]

## 왜
추출기가 `max` 를 «풀 구분자(`00 00 00 09`)까지»로 잡은 항목이 있다.
`/NAI_MAIN.BIN@32828` 은 본문이 18 B(`　１年　１月　１週`)인데 **max 가 96** 이었다.
그대로 되넣으면 **NUL 패딩이 뒤 문자열 여러 개를 통째로 지운다**
(실기 빌드에서 `%3d人`·`%2d/58…` 이 전부 사라졌다).

⚠️Shift-JIS 2바이트 안에는 `0x00` 이 없으므로 «첫 NUL»이 곧 문자열 끝이다.
★`max` 가 줄면 예산도 줄어든다 → 고친 뒤 반드시 `merge_tr.py` 를 다시 돌릴 것.
"""
import io, json, os, sys, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
JP = os.path.join(ROOT, 'work', 'jp')


def main():
    write = '--write' in sys.argv
    buf = {}
    stat = collections.Counter()
    show = []
    for name in ('exe_msg.json', 'exe_text.json'):
        p = os.path.join(ROOT, 'work', name)
        rows = json.load(io.open(p, encoding='utf-8'))
        for r in rows:
            f = r['file']
            if f not in buf:
                buf[f] = open(os.path.join(JP, f.lstrip('/')), 'rb').read()
            raw = buf[f][r['off']:r['off'] + r['max']]
            i = raw.find(b'\0')
            if i < 0 or i == r['max']:
                continue
            stat[name] += 1
            if len(show) < 8:
                show.append((f, r['off'], r['max'], i, r['ja'][:26]))
            r['max'] = i
        if write:
            json.dump(rows, io.open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('max 를 줄인 항목: %s' % dict(stat))
    for x in show:
        print('   %-16s @%-7d %3d -> %3d  %r' % x)
    print('' if write else '\n미리보기 — 반영하려면 --write')


if __name__ == '__main__':
    main()
