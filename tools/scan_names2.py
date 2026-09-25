# -*- coding: utf-8 -*-
"""고유명사 «표기 흔들림» 2차 검출 — 비슷한 한글 낱말을 묶어 본다

  python tools/scan_names2.py

## 원리
`scan_names.py` 는 «가타카나 한 개 -> 후보 여럿»을 봤다. 여기서는 반대로
**번역문에 나오는 한글 낱말끼리** 비슷한 것을 묶는다(조사 떼고 편집거리 1~2).
같은 이름을 두 가지로 적었으면 두 낱말이 한 묶음에 들어온다.

⚠️오탐이 많다 — «일부러 틀리게 쓴 대사»(八戦士/八剣士, ちりす/ティリス)와
   그냥 비슷하게 생긴 보통명사가 섞인다. **원문 대조 없이 고치지 말 것.**
"""
import collections, difflib, io, json, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

CTRL = re.compile(r'<[0-9A-F]{2}>')
HAN = re.compile(r'[가-힣]{2,}')
JOSA = ('이라는', '라는', '에게', '에서', '으로', '님의', '님이', '님을', '님은', '님과', '님께',
        '들의', '들이', '들을', '님', '은', '는', '이', '가', '을', '를', '의', '와', '과',
        '도', '로', '에', '만')


def stem(w):
    for j in sorted(JOSA, key=len, reverse=True):
        if w.endswith(j) and len(w) - len(j) >= 2:
            return w[:-len(j)]
    return w


def main():
    cor = M.corpus()
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    # 원문에 «가타카나»가 든 행만 본다 — 고유명사가 거기 있다
    freq = collections.Counter()
    for i, ko in kr.items():
        ja = cor.get(i, ('',))[0]
        if not re.search(r'[ァ-ヺー]{2,}', ja):
            continue
        for w in HAN.findall(CTRL.sub(' ', ko)):
            freq[stem(w)] += 1

    words = [w for w, k in freq.items() if k >= 2 and len(w) >= 2]
    words.sort()
    seen, groups = set(), []
    for w in words:
        if w in seen:
            continue
        near = [x for x in difflib.get_close_matches(w, words, n=6, cutoff=0.75)
                if x != w and x not in seen and abs(len(x) - len(w)) <= 1]
        if not near:
            continue
        g = [w] + near
        for x in g:
            seen.add(x)
        groups.append(sorted(g, key=lambda x: -freq[x]))
    groups.sort(key=lambda g: -sum(freq[x] for x in g))
    for g in groups:
        print('  '.join('%s×%d' % (x, freq[x]) for x in g))
    print('\n%d묶음' % len(groups))


if __name__ == '__main__':
    main()
