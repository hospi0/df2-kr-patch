# -*- coding: utf-8 -*-
"""전면 검수 표기 통일(2026-12-22 하스피 «병종일람 빼고는 모두 추천대로») — 원문에 그 낱말이 있는 줄만, 받침 바뀌면 조사도 맞춤
  젤드키아→젤도키아 · 주노운/주노온→주논 · 하스갈트→하스가르트 · 레이너트→레이나트 · 놀트→노르트 · 이삭→이사크 · 아지르→아질
  아니오→아니요(いいえ) · 병종목록→병종일람(兵種一覧)"""
import io, os, re, glob, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import merge_tr as M

R = [('ゼルドキア', '젤드키아', '젤도키아'), ('ジュノーン', '주노운', '주논'), ('ジュノーン', '주노온', '주논'),
     ('ハースガルト', '하스갈트', '하스가르트'), ('レイナート', '레이너트', '레이나트'), ('ノルト', '놀트', '노르트'),
     ('イサーク', '이삭', '이사크'), ('アジール', '아지르', '아질'), ('いいえ', '아니오', '아니요'), ('兵種一覧', '병종목록', '병종일람')]
PAIR = {'은': '는', '이': '가', '을': '를', '과': '와', '으로': '로', '이여': '여', '이야': '야', '이라고': '라고', '이라는': '라는', '이나': '나', '이랑': '랑'}
REV = {v: k for k, v in PAIR.items()}


def bat(c): return (ord(c) - 0xAC00) % 28 if '가' <= c <= '힣' else 0


def josa_fix(s, word):
    b = bat(word[-1]); rl = (ord(word[-1]) - 0xAC00) % 28 == 8
    def f(m):
        j = m.group(1)
        if b and j in REV and not (rl and j == '로'): j = REV[j]
        elif not b and j in PAIR: j = PAIR[j]
        return word + j
    keys = sorted(set(PAIR) | set(REV), key=len, reverse=True)
    return re.sub(re.escape(word) + '(' + '|'.join(keys) + ')(?![가-힣])', f, s)


def fix(ja, ko):
    new = ko
    for g, a, b in R:
        if g in ja and a in new:
            new = new.replace(a, b); new = josa_fix(new, b)
    return new


def main():
    sys.stdout.reconfigure(encoding='utf-8'); write = '--write' in sys.argv
    cor = M.corpus(); n = 0
    for p in sorted(glob.glob(os.path.join(ROOT, 'my files', '번역', '**', '*.tsv'), recursive=True)):
        L = io.open(p, encoding='utf-8').read().split('\n'); ch = False
        for i, l in enumerate(L):
            c = l.split('\t')
            if len(c) < 6 or c[0] not in cor: continue
            new = fix(cor[c[0]][0], c[5])
            if new != c[5]: print(c[0], '|', c[5][:60], '→', new[:60]); c[5] = new; L[i] = '\t'.join(c); ch = True; n += 1
        if ch and write: io.open(p, 'w', encoding='utf-8').write('\n'.join(L))
    sp = os.path.join(ROOT, 'work', 'space_restore.json'); SP = json.load(io.open(sp, encoding='utf-8')); chs = False
    for k, v in SP.items():
        if k in cor:
            new = fix(cor[k][0], v)
            if new != v: print(k, '(되살린 문장)', v[:50], '→', new[:50]); SP[k] = new; chs = True; n += 1
    if chs and write: json.dump(SP, io.open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    p = os.path.join(HERE, 'tr_names.py'); s = io.open(p, encoding='utf-8').read()
    if "30: '놀트'" in s:
        print('tr_names 30: 놀트 → 노르트'); n += 1
        if write: io.open(p, 'w', encoding='utf-8').write(s.replace("30: '놀트'", "30: '노르트'"))
    print('고침', n, '(쓰기)' if write else '(미리보기)')


if __name__ == '__main__':
    main()
