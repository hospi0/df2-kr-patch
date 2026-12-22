# -*- coding: utf-8 -*-
"""★같은 화자·같은 장면(같은 파일 연속 대사)에서 번역 말투가 바뀌는 곳 (2026-12-22 하스피 «이거 말투검사에 잡혔니?» —
  어머니 안나 START_01 #3 «붑니다» → #4 «할 것이다». 화자별 전체 집계는 대사 적은 화자를 놓쳤다)
  번역 줄 «마지막 문장 끝»만 본다: 존댓말(니다·니까·요·세요·시오·ㅂ시다·죠) / 하오(소·오·구려) / 반말(그 밖)
  같은 화자가 끊기지 않고 이어 말하는 묶음 안에서 존댓말↔반말이 섞이면 보고(하오는 따로 표시만). 원문 말투도 같이 적음."""
import os, re, sys, json, io, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import merge_tr as M, tr_names
from qa_tone import reg as jreg, sents

P = re.compile(r'(니다|니까|요|세요|시오|십시오|읍시다|ㅂ시다|합시다|갑시다|봅시다|죠|지요)$')
H = re.compile(r'(소|오|구려|시오)$')


NEND = re.compile(r'(다|군|구나|지|냐|니|라|자|어|아|야|해|게|걸|래|마|렴|거라|어라|아라|는가|던가|나)$')


def kreg(ko):
    """번역 줄 마지막 문장 끝 — «…»로 흐리거나 명사로 끝나면 None(안 셈)"""
    t = re.sub(r'<[0-9A-F]{2}>|%[-0-9]*l?[sdx]', ' ', ko).replace('|', ' ').strip(' 　')
    m = re.search(r'([가-힣]+)([!?.！？。~～ㅡ]*)$', t)
    if not m or t.endswith(('…', '‥')): return None
    w = m.group(1)
    if P.search(w): return 'P'
    if H.search(w) and not w.endswith(('보오', '도오')): return 'H'
    if NEND.search(w): return 'N'
    return None


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cor = M.corpus(); kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    spk = json.load(io.open(os.path.join(ROOT, 'work', 'eve_speaker.json'), encoding='utf-8'))
    byf = collections.defaultdict(list)
    for k in kr:
        m = re.match(r'(/[^#]+\.EVE)#(\d+)$', k)
        if m and k in spk and k in cor: byf[m.group(1)].append((int(m.group(2)), k))
    out = []
    for f, L in byf.items():
        L.sort(); run = []
        def flush():
            regs = [(k, kreg(kr[k])) for k in run]
            ks = {r for _, r in regs if r in ('P', 'N')}
            if len(ks) == 2:
                cnt = collections.Counter(r for _, r in regs if r)
                maj = 'P' if cnt['P'] >= cnt['N'] else 'N'
                for k, r in regs:
                    if r in ('P', 'N') and r != maj:
                        ja = cor[k][0]; jr = [jreg(s, True) for s in sents(ja, True)]; jr = [x for x in jr if x]
                        jl = jr[-1] if jr else None
                        if jl is not None and jl != maj: continue          # 원문도 이 줄만 말투가 다르면 번역이 맞다
                        out.append((k, '%d %s' % (spk[k], tr_names.NAMES.get(spk[k], '?')),
                                    '이 장면 대부분 %s인데 이 줄 %s' % ('존댓말' if maj == 'P' else '반말', '존댓말' if r == 'P' else '반말'),
                                    '원문 ' + ({'P': '존댓말', 'N': '반말'}.get(jr[-1], '?') if jr else '?'), ja[:70], kr[k][:80]))
        prev = None
        for idx, k in L:
            s = spk[k]
            if run and (s != prev or idx != prev_i + 1):
                flush(); run = []
            run.append(k); prev = s; prev_i = idx
        if run: flush()
    out.sort()
    p = os.path.join(ROOT, 'work', 'review', 'qa_말투장면.tsv')
    with io.open(p, 'w', encoding='utf-8') as fo:
        for r in out: fo.write('\t'.join(r) + '\n')
    print('같은 화자 이어 말하다 말투 바뀐 줄', len(out), '->', p)
    for r in out[:400]:
        if r[0].startswith('/START_01'): print(r)


if __name__ == '__main__':
    main()
