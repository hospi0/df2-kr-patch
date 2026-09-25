# -*- coding: utf-8 -*-
"""«고정 격자» 문자열의 줄 넘침을 꼬리 공백만 깎아 고친다 -> `my files/번역/**/*.tsv`

  python tools/fix_fixed_lines.py [--write]

## 무엇을 고치나
실행파일 설명창은 **한 줄이 고정 바이트**다. 번역문 한 줄이 1~2 B 만 길어도
마지막 글자가 **다음 줄 첫 칸으로 밀려** 아래 항목과 겹쳐 보인다.
(2026-08-24 실기: 전투 「작전선택」 메뉴 글자가 서로 겹침)

여기서는 **줄 끝의 공백만** 깎는다. 그걸로 안 되는 줄은 손대지 않고 남긴다
(문장을 줄이는 건 사람이 할 일 → [[feedback_kr_patch_verification]]).
⛔줄을 «합치거나 나누는» 일은 하지 않는다 — 조판이 바뀐다.
"""
import io, os, sys, glob, shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

BAK = os.path.join(ROOT, 'my files', '번역.bak4')
NL = M.NL


def grid(ja, budget):
    """«고정 격자»인가 — 원문이 예산을 정확히 채우고 모든 줄 길이가 같다"""
    l = ja.split(NL)
    return len(l) >= 2 and M.nbytes(ja) == budget and len(set(M.nbytes(x) for x in l)) == 1


def trim(line, want):
    """줄 끝 공백(반각·전각)만 깎아 `want` 바이트 이하로"""
    while M.nbytes(line) > want and line and line[-1] in ' 　':
        line = line[:-1]
    return line


def main():
    write = '--write' in sys.argv
    cor = M.corpus()
    ok = ng = 0
    for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if not c[0] or not c[5] or c[0] not in cor:
                out.append(l); continue
            ja, budget, mode = cor[c[0]]
            if mode == 'eve' or not grid(ja, budget) or c[5].count(NL) != ja.count(NL):
                out.append(l); continue
            jl, kl = ja.split(NL), c[5].split(NL)
            new = [trim(k, M.nbytes(j)) for j, k in zip(jl, kl)]
            ko = NL.join(new)
            if ko == c[5]:
                out.append(l); continue
            if M.check(c[0], ja, ko, budget, mode):
                ng += 1
                print('   ✗ %-24s 공백만으로는 부족 %r' % (c[0], ko[:40]))
                out.append(l); continue
            ok += 1
            print('   ✔ %-24s %r' % (c[0], ko[:46]))
            c[5] = ko
            out.append('\t'.join(c) + '\n'); hit = True
        if write and hit:
            rel = os.path.relpath(p, M.SRC)
            b = os.path.join(BAK, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            if not os.path.exists(b):
                shutil.copy2(p, b)
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('\n고친 행 %d / 손으로 줄여야 하는 행 %d  %s'
          % (ok, ng, '(원본 -> my files/번역.bak4/)' if write else '— 고치려면 --write'))


if __name__ == '__main__':
    main()
