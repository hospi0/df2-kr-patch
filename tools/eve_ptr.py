# -*- coding: utf-8 -*-
""".EVE 안 «LE u16 주소» 자리 확정 (2026-12-22) — 영문판이 정답표.

  python tools/eve_ptr.py      -> work/eve_ptr.json  {파일: [[주소자리, 가리키는 JP 오프셋], ...]}

## 방법
JP·EN 을 «코드 틈 / 문자열»로 자르고 코드 틈을 짝지은 뒤(개수가 다르면 difflib 정렬),
짝지은 틈에서 다른 바이트를 u16 LE 로 묶는다. 그 값이 «JP 위치 → EN 위치 사상»으로
정확히 EN 값이 되면 주소로 확정한다. ⇒ 다른 바이트가 전부 주소로 설명되어야 통과.
"""
import os, sys, json, difflib, struct, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import eve


def segs(d, ta, tb, lead):
    s = eve.strings(d, ta, tb, lead=lead)
    # 마커(문자열 앞 1 B)는 코드 틈 끝에 붙어 있다. 문자열 본문 = [a,b), 종단자는 다음 틈 머리.
    gaps, pos = [], 0
    for a, b in s:
        gaps.append((pos, a)); pos = b
    gaps.append((pos, len(d)))
    return s, gaps


def mapper(sj, gj, se, ge, pairs):
    """JP 오프셋 -> EN 오프셋 (짝지은 틈 안이면 같은 거리, 문자열 시작이면 문자열 시작)"""
    gm = {k: l for k, l in pairs}
    def f(x):
        for k, (a, b) in enumerate(gj):
            if a <= x < b or (x == b and k == len(gj) - 1):
                if k in gm and (gj[k][1] - gj[k][0]) == (ge[gm[k]][1] - ge[gm[k]][0]):
                    return ge[gm[k]][0] + (x - a)
                if k in gm and x == a:
                    return ge[gm[k]][0]
                return None
        for k, (a, b) in enumerate(sj):
            if x == a and k in gm and gm[k] < len(se):
                return se[gm[k]][0]
        return None
    return f


def analyze(fn, j, e, jt, et):
    sj, gj = segs(j, *jt, 0xA0)
    se, ge = segs(e, *et, 0x20)
    if True:   # ★개수가 같아도 영문판이 문자열을 넣고 뺀 파일이 있다(SPEECH06) -> 항상 정렬
        key = lambda d, g: [(b - a, d[a:a + 1]) for a, b in g]
        sm = difflib.SequenceMatcher(None, key(j, gj), key(e, ge), autojunk=False)
        pairs = [(m.a + t, m.b + t) for m in sm.get_matching_blocks() for t in range(m.size)]
    f = mapper(sj, gj, se, ge, pairs)
    ptrs, unexplained = [], []
    for k, l in pairs:
        (a, b), (c, d) = gj[k], ge[l]
        if b - a != d - c:
            unexplained.append(('len', a)); continue
        p = 0
        while p < b - a:
            if j[a + p] == e[c + p]:
                p += 1; continue
            ok = False
            for st in (p - 1, p):
                if st < 0 or st + 2 > b - a: continue
                vj = struct.unpack_from('<H', j, a + st)[0]
                ve = struct.unpack_from('<H', e, c + st)[0]
                if f(vj) == ve:
                    ptrs.append([a + st, vj]); ok = True; p = st + 2; break
            if not ok:   # ★보충: 영문판이 근처 코드를 바꿔 대조가 안 되는 주소 — 명령 모양으로 판정
                for st in (p - 1, p):
                    if st < 1 or st + 2 > b - a or j[a + st - 1] not in (0, 6, 7): continue
                    vj = struct.unpack_from('<H', j, a + st)[0]
                    if vj < len(j) and not any(x < vj <= y for x, y in sj):
                        ptrs.append([a + st, vj]); ok = True; p = st + 2; break
            if not ok:
                unexplained.append(('byte', a + p)); p += 1
    # ★짝 못 지은 코드 틈 + 길이 다른 틈 = 영문 대조 불가 -> «2x 10 ?? ?? 00 <주소>» 꼴만 받는다
    #   (`25 00`·`06`·`07` 꼴은 정렬 맞는 파일에서도 가짜가 나와 받지 않는다)
    paired = {k for k, l in pairs if (gj[k][1] - gj[k][0]) == (ge[l][1] - ge[l][0])}
    blind = [gj[k] for k in range(len(gj)) if k not in paired]
    have = {p for p, _ in ptrs}
    first = sj[0][0] if sj else len(j)
    def take(p):
        if p + 2 > len(j) or p in have: return
        v = struct.unpack_from('<H', j, p)[0]
        if first <= v < len(j) and not any(x < v <= y for x, y in sj):
            ptrs.append([p, v]); have.add(p)
    inside = lambda q: any(x <= q < y for x, y in sj)
    # (가) 어디서나: «2x 10 ?? ?? 00 <주소>» · «2x 10 ?? ?? 25 00 <주소>»
    for q in range(len(j) - 7):
        if j[q] in (0x29, 0x2A, 0x2B, 0x2E) and j[q + 1] == 0x10 and not inside(q):
            if j[q + 4] == 0: take(q + 5)
            elif j[q + 4] == 0x25 and j[q + 5] == 0: take(q + 6)
    # (나) 짝 없는 틈 안에서만: «06 <주소>» · «07 <주소>»
    #   ⛔12-22 `c5 07 00 | 29 10 …` 의 `07` 을 명령으로 보고 `00 29` 를 주소로 받아 고쳤더니
    #   뒤 조건 분기(29 10)가 깨져 FIELD_01 마을에서 크래시(오류 777). 높은 바이트 자리에서
    #   다른 명령이 시작되면 주소가 아니다.
    OPS10 = (0x11, 0x12, 0x14, 0x29, 0x2A, 0x2B, 0x2E, 0x2F, 0x84, 0xA0, 0xB1, 0xBD)
    for a, b in blind:
        for q in range(a, b - 2):
            if j[q] in (6, 7):
                if q + 3 < len(j) and j[q + 2] in OPS10 and j[q + 3] == 0x10:
                    continue
                take(q + 1)
    # 주소끼리 겹치면 안 된다
    ps = sorted(p for p, _ in ptrs)
    assert all(y - x >= 2 for x, y in zip(ps, ps[1:])), ('주소 겹침', [(x, y) for x, y in zip(ps, ps[1:]) if y - x < 2][:5])
    unexplained.append(('blind', len(blind), sum(b - a for a, b in blind)))
    return ptrs, unexplained, len(sj), len(se)


def main():
    nai = open(os.path.join(ROOT, 'work/jp/NAI_MAIN.BIN'), 'rb').read()
    enn = open(os.path.join(ROOT, 'work/en/NAI_MAIN.BIN'), 'rb').read()
    jt, et = eve.load_tables(nai), eve.load_tables(enn)
    out = {}
    for fn in sorted(os.listdir(os.path.join(ROOT, 'work/jp'))):
        if not fn.endswith('.EVE'): continue
        j = open(os.path.join(ROOT, 'work/jp', fn), 'rb').read()
        e = open(os.path.join(ROOT, 'work/en', fn), 'rb').read()
        ptrs, un, nj, ne = analyze(fn, j, e, jt, et)
        out['/' + fn] = sorted({tuple(x) for x in ptrs})
        print('%-13s 문자열 %3d/%3d  주소 %4d  설명 안 됨 %d %s' % (fn, nj, ne, len(out['/' + fn]), len(un), un[-1:] + un[:3]))
    json.dump(out, open(os.path.join(ROOT, 'work', 'eve_ptr.json'), 'w'), indent=0)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()


def rebuild(j, ptrs, bodies, want_map=False):
    """★.EVE 다시 짜기 — 문자열 본문을 바꾸고(길이 자유) 주소를 다시 계산한다.
    j = 원본 JP 바이트, ptrs = [[자리, 값]], bodies = {원본 본문 시작 a: (원본 끝 b, 새 본문 bytes)}
    """
    spans = sorted((a, b, nb) for a, (b, nb) in bodies.items())
    out = bytearray(); pos = 0; marks = []      # marks = (원본 위치, 그 뒤 누적 증감)
    acc = 0
    for a, b, nb in spans:
        out += j[pos:a]; out += nb
        acc += len(nb) - (b - a)
        marks.append((b, acc)); pos = b
    out += j[pos:]
    import bisect
    ends = [m[0] for m in marks]
    def newpos(x):
        k = bisect.bisect_right(ends, x) - 1      # 끝이 x 이하인 마지막 문자열까지의 누적
        return x + (marks[k][1] if k >= 0 else 0)
    for p, v in ptrs:
        np_, nv = newpos(p), newpos(v)
        assert nv < 0x10000, ('주소 넘침', p, v, nv)
        out[np_:np_ + 2] = struct.pack('<H', nv)
    return (bytes(out), newpos) if want_map else bytes(out)
