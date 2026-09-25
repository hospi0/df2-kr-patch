# -*- coding: utf-8 -*-
"""예산·창을 넘겨 «반영 안 된» 행을 뽑는다 (손으로 줄이기용)

  python tools/dump_fail.py [건너뛸수] [개수]
출력 = `id|초과바이트[W=창넘침]|번역문`
"""
import io, os, sys, glob
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M
skip = int(sys.argv[1]) if len(sys.argv) > 1 else 0
n = int(sys.argv[2]) if len(sys.argv) > 2 else 80
cor = M.corpus(); rows = []
for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
    for l in list(io.open(p, encoding='utf-8'))[1:]:
        c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
        if not c[0] or not c[5] or c[0] not in cor or '@' in c[0]:
            continue
        ja, b, mode = cor[c[0]]
        e = M.check(c[0], ja, c[5], b, mode)
        if not e:
            continue
        ov = 0
        for x in e:
            if '예산' in x:
                a, bb = x.replace('예산 ', '').replace('B', '').split('>')
                ov = int(a) - int(bb)
        rows.append('%s|%d%s|%s' % (c[0], ov, 'W' if any('창' in x for x in e) else '', c[5]))
print('남은 %d행' % len(rows))
for r in rows[skip:skip + n]:
    print(r)
