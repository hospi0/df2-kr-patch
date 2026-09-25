# -*- coding: utf-8 -*-
"""«고정 격자» 문자열의 사라진 줄바꿈을 되살린다 -> `my files/번역/**/*.tsv`

  python tools/split_fixed_lines.py [--write]

## 왜 필요한가
`merge_tr.norm` 이 원문의 `\\r`(=원본 `0x0A`)을 **지워** 버려서, `ja` 에 `|` 가 없었다.
그래서 번역자도 줄을 못 나눴고 번역문이 «한 줄»로 남았다. 실행파일 설명창은
**한 줄이 고정 바이트**라 그대로 넣으면 글자가 창 밖으로 밀리거나 아예 안 보인다.
(2026-08-24 실기: 「작전선택」에서 `第１戦列`·`第２戦列` 설명이 안 뜸)

## 어떻게 나누나
원문 줄마다 **바이트 용량**이 정해져 있다. 그 용량 안에서 **낱말 경계(공백)** 로
끊어 채운다. 마지막 줄까지 못 담으면 **손대지 않고 보고**한다 — 문장을 줄이는 건
사람이 할 일이다.
⚠️줄을 이을 때 공백을 잃으면 낱말이 붙는다 → 자를 때 그 자리 공백은 버린다.
"""
import io, os, sys, glob, shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

BAK = os.path.join(ROOT, 'my files', '번역.bak5')
NL = M.NL


def grid(ja, budget):
    l = ja.split(NL)
    return len(l) >= 2 and M.nbytes(ja) == budget and len(set(M.nbytes(x) for x in l)) == 1


def wrap(text, caps):
    """`caps` 바이트 용량 목록에 맞춰 낱말 경계로 끊는다 -> 줄 목록 (실패하면 None)"""
    out, rest = [], text
    for k, cap in enumerate(caps):
        rest = rest.lstrip(' ') if k else rest
        if M.nbytes(rest) <= cap:
            out.append(rest); rest = ''
            out += [''] * (len(caps) - len(out))
            return out
        # 용량까지 채우되 마지막 공백에서 끊는다
        cut, n = 0, 0
        for j, ch in enumerate(rest):
            n += 1 if ch.isascii() else 2
            if n > cap:
                break
            cut = j + 1
        sp = rest.rfind(' ', 0, cut)
        if sp > 0:
            cut = sp
        if cut <= 0:
            return None
        out.append(rest[:cut])
        rest = rest[cut:]
    return None if rest.strip() else out


def main():
    write = '--write' in sys.argv
    cor = M.corpus()
    ok, ng = 0, []
    for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if not c[0] or not c[5] or c[0] not in cor:
                out.append(l); continue
            ja, budget, mode = cor[c[0]]
            if mode == 'eve' or not grid(ja, budget) or c[5].count(NL) >= ja.count(NL):
                out.append(l); continue
            caps = [M.nbytes(x) for x in ja.split(NL)]
            got = wrap(c[5].replace(NL, ' ').rstrip(), caps)
            ko = NL.join(got).rstrip() if got else None
            if not ko or M.check(c[0], ja, ko, budget, mode):
                ng.append((c[0], caps, c[5]))
                out.append(l); continue
            ok += 1
            print('   ✔ %-24s %r' % (c[0], ko[:52]))
            c[5] = ko
            out.append('\t'.join(c) + '\n'); hit = True
        if write and hit:
            rel = os.path.relpath(p, M.SRC)
            b = os.path.join(BAK, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            if not os.path.exists(b):
                shutil.copy2(p, b)
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('\n나눈 행 %d / 손으로 줄여야 하는 행 %d  %s'
          % (ok, len(ng), '(원본 -> my files/번역.bak5/)' if write else '— 고치려면 --write'))
    for i, caps, ko in ng:
        print('   ✗ %-24s 줄용량 %s | %s' % (i, caps, ko[:56]))


if __name__ == '__main__':
    main()
