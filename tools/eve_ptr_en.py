# -*- coding: utf-8 -*-
""".EVE 주소 — «영문판으로 확인된 것만» (2026-12-22, 하스피 «짐작 말고 영문판 기준»)

  python tools/eve_ptr_en.py   -> work/eve_ptr_en.json  + 보고

방법: JP·EN 에서 문자열 본문을 뺀 «코드 바이트열»을 만들고, 바이트 단위 difflib 로 정렬한다.
  · 정렬된 코드 바이트끼리 위치 사상 f(JP 위치) -> EN 위치 를 만든다(문자열 시작도 사상).
  · JP 코드의 u16 값 v 가 EN 대응 자리의 u16 값과 «f(v)» 로 정확히 맞으면 주소로 확정.
  · 값이 같아도(v == EN 값) f(v) == v 이면 «영향 없음»이라 따로 센다.
⛔명령 모양 짐작으로 주소를 받지 않는다. 확인 안 된 u16 은 «미확정»으로 보고만 한다.
"""
import os, sys, json, struct, difflib, bisect
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import eve


def code_stream(d, spans):
    """문자열 본문을 뺀 (원래 위치, 바이트) 목록 + 문자열 시작 위치 목록"""
    pos = []; k = 0
    starts = [a for a, b in spans]
    inb = bytearray(len(d))
    for a, b in spans:
        inb[a:b] = b'\x01' * (b - a)
    for i in range(len(d)):
        if not inb[i]:
            pos.append(i)
    return pos, starts


def analyze(j, e, jt, et):
    sj = eve.strings(j, *jt); se = eve.strings(e, *et, lead=0x20)
    pj, stj = code_stream(j, sj); pe, ste = code_stream(e, se)
    bj = bytes(j[i] for i in pj); be = bytes(e[i] for i in pe)
    sm = difflib.SequenceMatcher(None, bj, be, autojunk=False)
    fmap = {}
    for blk in sm.get_matching_blocks():
        for t in range(blk.size):
            fmap[pj[blk.a + t]] = pe[blk.b + t]
    # 문자열 시작 사상: 문자열 바로 앞 코드 바이트(표식)가 사상되면 그 다음
    for a, b in sj:
        if a - 1 in fmap:
            fmap.setdefault(a, fmap[a - 1] + 1)
    # 문자열 끝(종단자 자리) = 코드 바이트라 이미 사상됨
    # 「같은 opcode 자리, 값만 다른」 곳 = sm 의 replace 덩어리 중 길이가 같은 것
    ptrs, unconf = [], []
    for tag, i1, i2, k1, k2 in sm.get_opcodes():
        if tag != 'replace' or (i2 - i1) != (k2 - k1):
            if tag == 'replace' or tag == 'delete' or tag == 'insert':
                unconf.append((tag, pj[i1] if i1 < len(pj) else len(j), i2 - i1, k2 - k1))
            continue
        q = i1
        while q < i2:
            done = False
            for st in (q - 1, q):
                if st < 0 or st + 1 >= len(pj): continue
                p = pj[st]
                if pj[st + 1] != p + 1: continue          # u16 두 바이트가 붙어 있어야
                ep = pe[k1 + (st - i1)] if 0 <= k1 + (st - i1) < len(pe) else None
                if ep is None or ep + 1 >= len(e): continue
                vj = struct.unpack_from('<H', j, p)[0]; ve = struct.unpack_from('<H', e, ep)[0]
                if fmap.get(vj) == ve:
                    ptrs.append([p, vj]); q = st + 2; done = True; break
            if not done:
                unconf.append(('값', pj[q], 1, 1)); q += 1
    # 값이 같은 주소(목적지가 첫 문자열 앞) — f(v)==v 인 경우: 고칠 필요 없지만 기록
    return sorted({tuple(x) for x in ptrs}), unconf, len(sj), len(se)


def main():
    jt = eve.load_tables(open(os.path.join(ROOT, 'work/jp/NAI_MAIN.BIN'), 'rb').read())
    et = eve.load_tables(open(os.path.join(ROOT, 'work/en/NAI_MAIN.BIN'), 'rb').read())
    out, rep = {}, {}
    old = json.load(open(os.path.join(ROOT, 'work', 'eve_ptr.json')))
    for fn in sorted(os.listdir(os.path.join(ROOT, 'work/jp'))):
        if not fn.endswith('.EVE'): continue
        j = open(os.path.join(ROOT, 'work/jp', fn), 'rb').read()
        e = open(os.path.join(ROOT, 'work/en', fn), 'rb').read()
        ptrs, un, nj, ne = analyze(j, e, jt, et)
        out['/' + fn] = ptrs
        o = {tuple(x) for x in old['/' + fn]}; n = set(ptrs)
        rep[fn] = dict(확정=len(n), 옛판정만=sorted(o - n)[:6], 옛판정수=len(o - n), 새로만=len(n - o), 미확정=len(un))
        print('%-13s 확정 %4d · 옛 판정에만 %3d · 새로 %3d · 미확정 덩어리 %3d' % (fn, len(n), len(o - n), len(n - o), len(un)))
    json.dump(out, open(os.path.join(ROOT, 'work', 'eve_ptr_en.json'), 'w'), indent=0)
    json.dump(rep, open(os.path.join(ROOT, 'work', 'eve_ptr_en_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=list)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
