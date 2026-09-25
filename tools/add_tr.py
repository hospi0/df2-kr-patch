# -*- coding: utf-8 -*-
"""**새로 번역한 항목**을 번역표에 추가한다 -> `my files/번역/exe_ui.tsv`

  python tools/add_tr.py work/fix.tsv [--write]

`work/fix.tsv` = `번호<TAB>번역` (번호 = `work/over.json` 첨자)

## `apply_fix.py` 와 다른 점
`apply_fix` 는 **이미 TSV 에 있는 행**의 번역문을 고친다(`c[5]` 가 비면 건너뛴다).
미추출·미번역 항목은 TSV 에 «행 자체가 없어» 되쓸 자리가 없다.
⇒ 여기서는 한 파일(`exe_ui.tsv`)에 **행을 새로 만들어** 쌓는다.

★되쓰기 전에 `merge_tr.check` 로 다시 검사한다 — 통과 못 한 행은 안 쓴다.
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

DST = os.path.join(M.SRC, 'exe_ui.tsv')
HEAD = 'id\tfile\toff\tmax\tja\tko\n'


def load_dst():
    """{id: 행} — 이미 있는 행은 덮어쓴다"""
    rows = {}
    if os.path.exists(DST):
        for l in list(io.open(DST, encoding='utf-8'))[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if c[0]:
                rows[c[0]] = c
    return rows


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
    for i, ko in sorted(fix.items()):
        r = over[i]
        ja, budget, mode = cor[r['id']]
        e = M.check(r['id'], ja, ko, budget, mode)
        if e:
            ng.append((i, r['id'], ko, '; '.join(e)))
        else:
            ok[r['id']] = (ko, ja, budget)
    if write:
        rows = load_dst()
        for k, (ko, ja, budget) in ok.items():
            f, off = k.split('@') if '@' in k else (k, '')
            rows[k] = [k, f, off, str(budget), ja.replace('\r', '|').replace('\n', '|'), ko]
        with io.open(DST, 'w', encoding='utf-8', newline='\r\n') as fp:
            fp.write(HEAD)
            for k in sorted(rows):
                fp.write('\t'.join(rows[k]) + '\n')
    print('입력 %d행 -> 통과 %d / 실패 %d%s'
          % (len(fix), len(ok), len(ng),
             (' / %s 에 %d행' % (os.path.basename(DST), len(load_dst()))) if write else ' (미리보기)'))
    for x in ng[:200]:
        print('   #%-5d %-24s %s\n           %s' % (x[0], x[1], x[3], x[2][:56]))


if __name__ == '__main__':
    main()
