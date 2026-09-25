# -*- coding: utf-8 -*-
"""번역표(dict)를 TSV 의 `ko` 칸에 채워 넣고 **예산을 검사**한다.

  python tools/fill_tsv.py <tsv> <모듈>.<딕트이름> [--key rec|id|ja]

## 예산 계산
이 표들은 **평문 Shift-JIS** 다(`.EVE` 1바이트 표가 안 통한다).
- 한글 1자 = **2 B** (한자 칸의 SJIS 코드를 쓰므로)
- 전각 기호(`＆`·`：`·`　`) = 2 B, 반각 ASCII = 1 B
⇒ `max` 를 넘으면 **★초과**로 표시하고 채우지 않는다. 넘긴 채 빌드하면 잘린다.
"""
import importlib, io, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def nbytes(s):
    """실행파일·테이블에서 이 문자열이 차지할 바이트 수"""
    return sum(1 if c.isascii() else 2 for c in s)


def load_map(spec):
    mod, name = spec.rsplit('.', 1)
    return getattr(importlib.import_module(mod), name)


def main(path, spec, key='rec'):
    table = load_map(spec)
    lines = list(io.open(path, encoding='utf-8'))
    head = lines[0].rstrip('\r\n').split('\t')
    out = [lines[0]]
    n = over = miss = 0
    for l in lines[1:]:
        c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
        if key == 'rec':
            k = int(c[0].rsplit('#', 1)[1].split('.')[0])
        elif key == 'id':
            k = c[0]
        else:
            k = c[4]
        ko = table.get(k)
        if ko is None:
            miss += 1
        elif nbytes(ko) > int(c[3]):
            over += 1
            print('  ★초과 %-26s max %-3s ko=%s (%dB)' % (c[0][:26], c[3], ko, nbytes(ko)))
        else:
            c[5] = ko; n += 1
        out.append('\t'.join(c) + '\n')
    io.open(path, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('%s  채움 %d / 예산초과 %d / 표에 없음 %d'
          % (os.path.basename(path), n, over, miss))


if __name__ == '__main__':
    a = sys.argv[1:]
    key = 'rec'
    if '--key' in a:
        i = a.index('--key'); key = a[i + 1]; a = a[:i] + a[i + 2:]
    main(a[0], a[1], key)
