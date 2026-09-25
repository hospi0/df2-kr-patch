# -*- coding: utf-8 -*-
"""번역표(`tr_*.py`)를 `my files/추출/*.tsv` 의 `ko` 칸에 채우고 **예산을 검사**한다.

  python tools/apply_tr.py

★TSV 는 `export_tsv.py` 가 «다시 만드는» 산출물이다. 번역은 TSV 가 아니라
  **`tr_*.py` 에 있어야** 다시 뽑아도 안 날아간다. 이 스크립트가 둘을 잇는다.

예산 계산 = 이 표들은 **평문 Shift-JIS** 다. 한글 1자 = **2 B**(한자 칸의 SJIS 코드),
반각 ASCII = 1 B. `max` 를 넘으면 채우지 않고 **★초과**로 알린다.
"""
import io, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'my files', '추출')

import tr_names, tr_castle, tr_job, tr_magic, tr_item          # noqa: E402
try:
    import tr_ui
except ImportError:
    tr_ui = None


def nbytes(s):
    return sum(1 if c.isascii() else 2 for c in s)


def rec_of(i):
    return int(i.rsplit('#', 1)[1].split('.')[0])


def field_of(i):
    return i.rsplit('.', 1)[1] if '.' in i.rsplit('#', 1)[-1] else 'name'


def pick(fname, c):
    """(파일, 행) -> 번역문 또는 None"""
    i, f, ja = c[0], c[1], c[4]
    if fname.startswith('04'):
        return tr_names.NAMES.get(rec_of(i))
    if fname.startswith('05'):
        return tr_castle.CASTLES.get(rec_of(i))
    if fname.startswith('06'):
        return (tr_job.HEISYU if 'HEISYU' in f else tr_job.JOB).get(rec_of(i))
    if fname.startswith('07'):
        return tr_magic.TARGETS.get(ja) if field_of(i) == 'target' \
            else tr_magic.NAMES.get(rec_of(i))
    if fname.startswith('08'):
        fl = field_of(i)
        if fl == 'kind':
            return tr_item.KINDS.get(ja)
        return {'name': tr_item.NAMES, 'desc1': tr_item.DESC1,
                'desc2': tr_item.DESC2}[fl].get(rec_of(i))
    if fname.startswith('09') and tr_ui:
        return tr_ui.UI.get(ja)
    return None


def main():
    tot = [0, 0, 0]
    for fname in sorted(os.listdir(OUT)):
        if not fname.endswith('.tsv') or fname[:2] not in ('04', '05', '06', '07', '08', '09'):
            continue
        p = os.path.join(OUT, fname)
        lines = list(io.open(p, encoding='utf-8'))
        out = [lines[0]]
        n = over = miss = 0
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            ko = pick(fname, c)
            if ko is None:
                miss += 1
            elif nbytes(ko) > int(c[3]):
                over += 1
                print('  ★초과 %-30s max %-3s %s (%dB)' % (c[0][:30], c[3], ko, nbytes(ko)))
            else:
                c[5] = ko; n += 1
            out.append('\t'.join(c) + '\n')
        io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
        print('%-22s 채움 %4d / 초과 %2d / 미번역 %4d' % (fname, n, over, miss))
        tot[0] += n; tot[1] += over; tot[2] += miss
    print('\n합계  채움 %d / 예산초과 %d / 미번역 %d' % tuple(tot))


if __name__ == '__main__':
    main()
