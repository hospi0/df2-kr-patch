# -*- coding: utf-8 -*-
"""원본에 «줄바꿈(0x0A)»이 있는데 추출된 `ja` 에는 `|` 가 없는 항목을 찾는다

  python tools/scan_lost_nl.py

## 왜 치명적인가
실행파일 설명창은 **한 줄 20 B(전각 10칸) × 3줄** 고정이다. 줄바꿈은 «조판»이지
장식이 아니다. 추출기가 `0x0A` 를 흘려버리면
  · `ja` 에 `|` 가 없다 → 번역자도 줄을 못 나눈다
  · `insert.py` 는 `|` → `0x0A` 로만 되돌리므로 **줄바꿈이 통째로 사라진 채** 기록된다
  · 게임은 20 B 씩 끊어 그리므로 **글자가 창 밖으로 밀리거나 창이 비어 보인다**

실기 증상: 전투 「작전선택」에서 `第１戦列`·`第２戦列` 을 골라도 설명이 안 뜬다.
(2026-08-24 사용자 제보)

⚠️`max` 는 줄바꿈을 **포함한** 길이다. 그래서 「예산 검사」로는 원리상 안 잡힌다.
"""
import io, json, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

JP = os.path.join(ROOT, 'work', 'jp')
_cache = {}


def raw(f):
    if f not in _cache:
        _cache[f] = open(os.path.join(JP, f.lstrip('/')), 'rb').read()
    return _cache[f]


def main():
    cor = M.corpus()
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    bad = []
    for i, (ja, b, mode) in cor.items():
        m = re.match(r'^(/[^@#]+)@(\d+)$', i)
        if not m:
            continue
        f, off = m.group(1), int(m.group(2))
        try:
            d = raw(f)
        except Exception:
            continue
        blob = d[off:off + b]
        n = blob.count(0x0A)
        if n and ja.count('|') < n:
            bad.append((i, n, ja.count('|'), ja, kr.get(i)))
    bad.sort()
    for i, n, g, ja, ko in bad:
        print('%-26s 원본 줄바꿈 %d, ja 에는 %d' % (i, n, g))
        print('     ja %r' % ja)
        print('     ko %r' % ko)
    print('\n★줄바꿈이 사라진 항목 %d개' % len(bad))


if __name__ == '__main__':
    main()
