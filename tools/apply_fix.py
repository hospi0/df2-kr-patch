# -*- coding: utf-8 -*-
"""손으로 다듬은 번역을 번역 TSV 에 되쓴다.

  python tools/apply_fix.py work/fix.tsv [--write]

`work/fix.tsv` = `번호<TAB>새 번역` (번호 = `work/over.json` 의 배열 첨자)
`work/over.json` 은 `tools/trim.py` 다음에 남은 **초과행 목록**이다.

★되쓰기 전에 **다시 검사한다** — 예산·창·제어코드를 통과 못 하면 그 행은 **안 쓴다**.
  (통과 못 한 행은 그대로 남아 다음 회차에 다시 잡힌다.)
⚠️원본은 `my files/번역.bak/` 에 이미 있다(`trim.py` 가 남긴다).
"""
import io, json, os, re, sys, glob

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M


def main():
    src = sys.argv[1]
    write = '--write' in sys.argv
    over = json.load(io.open(os.path.join(ROOT, 'work', 'over.json'), encoding='utf-8'))
    cor = M.corpus()
    fix = {}
    for l in io.open(src, encoding='utf-8'):
        l = l.rstrip('\r\n')
        if not l or '\t' not in l:
            continue
        a, b = l.split('\t', 1)
        if a.strip().isdigit():
            fix[int(a)] = b
    ok, ng = {}, []
    for i, ko in fix.items():
        r = over[i]
        ja, budget, mode = cor[r['id']]
        e = M.check(r['id'], ja, ko, budget, mode)
        if e:
            ng.append((i, r['id'], ko, '; '.join(e)))
        else:
            ok[r['id']] = ko
    n = 0
    if write:
        for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
            lines = list(io.open(p, encoding='utf-8'))
            out, hit = [lines[0]], False
            for l in lines[1:]:
                c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
                if c[0] in ok and c[5]:
                    c[5] = ok[c[0]]
                    out.append('\t'.join(c) + '\n')
                    hit = True; n += 1
                else:
                    out.append(l)
            if hit:
                io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('입력 %d행 -> 통과 %d / 실패 %d%s' % (len(fix), len(ok), len(ng),
                                              (' / 되쓴 행 %d' % n) if write else ' (미리보기)'))
    for x in ng[:200]:
        print('   #%-5d %-24s %s\n           %s' % (x[0], x[1], x[3], x[2][:56]))


if __name__ == '__main__':
    main()
