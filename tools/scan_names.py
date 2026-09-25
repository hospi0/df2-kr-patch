# -*- coding: utf-8 -*-
"""고유명사 표기 흔들림을 찾는다 — 원문 «가타카나 낱말»별로 번역문의 표기를 모은다

  python tools/scan_names.py            # 흔들리는 것만
  python tools/scan_names.py --all      # 전부

## 원리
`ja` 에서 가타카나 덩어리(길이 2 이상)를 뽑고, 같은 행 `ko` 에서 **한글 덩어리**를 뽑는다.
한 가타카나가 든 행들을 모아 «그 행에만 자주 나오는 한글 낱말»을 후보로 세운다.
  점수 = (그 가타카나가 있는 행에서의 빈도) / (전체 행에서의 빈도)
점수가 높고 빈도가 충분한 한글 낱말이 그 이름의 표기다. 두 개 이상 나오면 **흔들린 것**.
"""
import collections, io, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

KATA = re.compile(r'[ァ-ヺー]{2,}')
HAN = re.compile(r'[가-힣]{2,}')
CTRL = re.compile(r'<[0-9A-F]{2}>')


def main():
    show_all = '--all' in sys.argv
    rows = []
    for i, (ja, b, mode) in ((k, v) for k, v in M.corpus().items()):
        pass
    cor = M.corpus()
    tr = M.merged() if hasattr(M, 'merged') else None
    # 번역표는 merge_tr 이 만든 결과를 다시 읽는다
    import json
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    pairs = []
    for i, ko in kr.items():
        if i not in cor:
            continue
        ja = cor[i][0]
        pairs.append((ja, CTRL.sub(' ', ko)))

    tot = collections.Counter()
    for ja, ko in pairs:
        for w in set(HAN.findall(ko)):
            tot[w] += 1

    byname = collections.defaultdict(list)
    for ja, ko in pairs:
        for n in set(KATA.findall(ja)):
            byname[n].append(ko)

    out = []
    for n, kos in byname.items():
        if len(kos) < 2:
            continue
        c = collections.Counter()
        for ko in kos:
            for w in set(HAN.findall(ko)):
                c[w] += 1
        cand = []
        for w, k in c.items():
            if k < 2:
                continue
            score = k / tot[w]
            if score >= 0.7 and abs(len(w) - len(n)) <= 3:
                cand.append((k, w))
        cand.sort(reverse=True)
        if not cand:
            continue
        if show_all or len(cand) > 1:
            out.append((len(kos), n, cand))
    out.sort(reverse=True)
    for total, n, cand in out:
        print('%-14s (%3d행)  %s' % (n, total, '  '.join('%s×%d' % (w, k) for k, w in cand[:8])))
    print('\n%d개' % len(out))


if __name__ == '__main__':
    main()
