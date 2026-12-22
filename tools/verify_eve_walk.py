# -*- coding: utf-8 -*-
"""★빌드된 .EVE 검산 (2026-12-22) — 걷기 해석기 기준
  python tools/verify_eve_walk.py [빌드 폴더]
  ① 새 파일이 걷기 해석기로 끝까지 걸어지는가
  ② 원본의 «문자열 본문·주소 칸» 밖 바이트가 새 자리에 그대로인가
  ③ 새 파일을 걸어 얻은 주소 = 원본 주소의 새 위치 (개수·값 모두)
"""
import os, sys, json, io, struct, bisect, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import eve_walk as EW


def main(bd):
    W = json.load(open(os.path.join(ROOT, 'work', 'eve_walk.json')))
    global PG
    PG = json.load(open(os.path.join(bd, 'eve_pages.json')))
    tot = collections.Counter(); bad = []
    for f in sorted(W):
        j = open(os.path.join(ROOT, 'work/jp') + f, 'rb').read()
        n = open(os.path.join(bd) + f, 'rb').read()
        wn = EW.Walk(n, EW.kind(f[1:])).run()
        if wn.err: bad.append((f, '걷기 실패', wn.err)); continue
        # 새 문자열 → 원본 문자열 대응 (쪽 나눔은 같은 원본 문자열 안에 여러 개)
        tj = W[f]['texts']; tn = wn.texts
        # 원본 문자열 시작 순서대로, 새 파일에서 «원본 코드 틈»이 같은지 비교하며 사상 만들기
        # 원본 코드 조각 = 문자열 사이 바이트
        ja = [(a, b) for a, b, c in tj]
        segs_j = [(0, ja[0][0])] + [(ja[k][1], ja[k + 1][0]) for k in range(len(ja) - 1)] + [(ja[-1][1], len(j))]
        # 새 파일: 쪽 나눔(15 00 84 10 .. 85 / bd 10 .. be)으로 생긴 문자열을 묶는다
        na = [(a, b) for a, b, c in tn]
        pages = {int(k): v for k, v in PG.get(f, {}).items()}
        merged = []; q = 0
        for a, b in ja:
            m = pages.get(a, 1)
            if q + m > len(na): break
            grp = na[q:q + m]
            for (x1, y1), (x2, y2) in zip(grp, grp[1:]):     # 쪽 나눔 사이 = 00 + 화자 명령 + 85/BE
                g = n[y1:x2]
                assert len(g) == 7 and g[0] == 0 and g[1] in (0x84, 0xBD) and g[6] in (0x85, 0xBE), (f, a, g.hex())
            merged.append((grp[0][0], grp[-1][1])); q += m
        if len(merged) != len(ja):
            bad.append((f, '문자열 수', len(ja), len(merged), len(tn))); continue
        segs_n = [(0, merged[0][0])] + [(merged[k][1], merged[k + 1][0]) for k in range(len(merged) - 1)] + [(merged[-1][1], len(n.rstrip(b'\0')) if len(n.rstrip(b'\0')) >= merged[-1][1] else len(n))]
        pj = {p for p, v in W[f]['ptrs']}
        # 사상
        starts_j = [s for s, e in segs_j]; starts_n = [s for s, e in segs_n]
        def newpos(x):
            i = bisect.bisect_right(starts_j, x) - 1
            s, e = segs_j[i]
            if x <= e: return starts_n[i] + (x - s)
            return None
        diff = 0
        for (s, e), (s2, e2) in zip(segs_j, segs_n):
            L = e - s
            if f == f and (e2 - s2) < L and (s, e) == segs_j[-1]:
                L = min(L, e2 - s2)
            for t in range(L):
                x = s + t
                if x in pj or x - 1 in pj: continue
                if s2 + t >= len(n) or n[s2 + t] != j[x]: diff += 1
        want = sorted((newpos(p), newpos(v) if newpos(v) is not None else -1) for p, v in W[f]['ptrs'])
        got = sorted((p, v) for p, v in wn.ptrs)
        okp = want == got
        tot['파일'] += 1; tot['코드바이트어긋남'] += diff; tot['주소불일치파일'] += (not okp); tot['주소'] += len(got)
        if diff or not okp: bad.append((f, '코드어긋남', diff, '주소일치', okp))
    print(dict(tot)); [print(' ', b) for b in bad]
    return not bad


def SPLITS(n, a, b):
    """쪽 나눔으로 끼운 바이트열 후보 (그 자리 그대로면 쪽 나눔)"""
    seg = n[a:b]
    if len(seg) == 8 and seg[:2] == b'\x15\x00' and seg[2] in (0x84, 0xBD) and seg[3] == 0x10 and seg[7] in (0x85, 0xBE):
        return [seg]
    return []


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ok = main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'work', 'build'))
    print('✅통과' if ok else '⛔실패')
