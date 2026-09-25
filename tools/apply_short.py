# -*- coding: utf-8 -*-
"""손으로 줄인 번역문을 TSV 에 되쓴다 -> `my files/번역/**/*.tsv`

  python tools/apply_short.py work/short.tsv [--write]

`work/short.tsv` = `id<TAB>줄인 번역문`

## 왜 손으로 줄이나
예산을 넘긴 행이 1,104개인데 **중앙값 5바이트(한글 2~3자)** 초과다.
규칙 자동 압축은 띄어쓰기를 뭉개거나(`제안에 또하나다른영혼이`) 문맥을 모르고 치환해
말을 깨뜨린다(`영혼으로부터`->`영혼으에서`). ⇒ 문장을 줄이는 건 사람이 한다.

★되쓰기 전에 `merge_tr.check` 로 다시 재고, **통과한 것만** 쓴다.
"""
import io, os, sys, glob, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M


def main(argv):
    src, write = argv[0], '--write' in argv
    cor = M.corpus()
    new = {}
    for l in io.open(src, encoding='utf-8'):
        l = l.rstrip('\r\n')
        if not l or '\t' not in l:
            continue
        i, ko = l.split('\t', 1)
        new[i.strip()] = ko
    ok, ng = {}, []
    for i, ko in new.items():
        if i not in cor:
            ng.append((i, '코퍼스에 없는 id')); continue
        ja, b, mode = cor[i]
        e = M.check(i, ja, ko, b, mode)
        if e:
            ng.append((i, '; '.join(e)))
        else:
            ok[i] = ko
    n = 0
    if write:
        for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
            lines = list(io.open(p, encoding='utf-8'))
            out, hit = [lines[0]], False
            for l in lines[1:]:
                c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
                if c[0] in ok:
                    c[5] = ok[c[0]]
                    out.append('\t'.join(c) + '\n'); hit = True; n += 1
                else:
                    out.append(l)
            if hit:
                io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('입력 %d행 -> 통과 %d / 실패 %d%s'
          % (len(new), len(ok), len(ng), (' / TSV %d행 갱신' % n) if write else ' (미리보기)'))
    for i, why in ng[:40]:
        print('   ✗ %-24s %s' % (i, why))


if __name__ == '__main__':
    main(sys.argv[1:])
