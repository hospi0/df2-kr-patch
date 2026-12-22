# -*- coding: utf-8 -*-
"""★줄마다 원문 말투 ↔ 번역 말투 대조(2026-12-22, 하스피 «이거 말투검사에 잡혔니?» — 화자별 집계는 대사 적은 화자(어머니 안나)를 놓침)
  원문 문장 끝 = です·ます·でしょう·ください·ません·ました·ましょう… → 존댓말 / だ·である·だろう·のだ·ぞ·ぜ·よ(동사 끝) … → 반말
  번역 문장 끝 = 니다·요·세요·시오·죠… → 존댓말 / 그 밖 한글 끝 → 반말
  «문장 끝마다» 짝지어 원문 존댓말인데 번역 반말(또는 반대)인 줄 → work/review/qa_말투줄.tsv (보고만)"""
import os, re, sys, json, io
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import merge_tr as M, tr_names, qa_common as Q

JP_POL = re.compile(r'(です|ます|でしょう|ください|ません|ました|ましょう|ませ|でした|ございます|下さい|なさい|まして|ですわ|ますわ|ですね|ますね|ですよ|ますよ|ですか|ますか)[。！？…、！？!?　 ]*$')
JP_PLN = re.compile(r'(だ|である|だろう|のだ|んだ|ぞ|ぜ|だよ|だな|だね|ない|るな|れ|ろ|よう|ぞい|じゃ|わい|かい|かな|のか|たな|たぞ|たか|ている|ていた|た|る|う)[。！？…、！？!?　 ]*$')
KO_POL = re.compile(r'(니다|니까|세요|시오|에요|예요|해요|어요|아요|지요|죠|군요|네요|나요|가요|래요|게요|까요|십시오|ㅂ죠|요)[!?.…！？。,]*$')


def sents(t, jp):
    t = re.sub(r'<[0-9A-F]{2}>|%[-0-9]*l?[sdx]', ' ', t).replace('|', ' ')
    sp = r'(?<=[。！？!?])' if jp else r'(?<=[.!?！？。])'
    return [s.strip(' 　…') for s in re.split(sp, t) if re.search(r'[ぁ-んァ-ン一-龥가-힣]', s)]


def reg(s, jp):
    if jp:
        if JP_POL.search(s): return 'P'
        if JP_PLN.search(s): return 'N'
        return None
    m = re.search(r'([가-힣]+)[!?.…！？。,~～ㅡ]*$', s)
    if not m: return None
    return 'P' if KO_POL.search(m.group(1)) else 'N'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cor = M.corpus(); kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    spk = json.load(io.open(os.path.join(ROOT, 'work', 'eve_speaker.json'), encoding='utf-8'))
    out = []
    for k, ko in kr.items():
        if k not in cor: continue
        ja = cor[k][0]
        a = [reg(s, True) for s in sents(ja, True)]; b = [reg(s, False) for s in sents(ko, False)]
        a = [x for x in a if x]; b = [x for x in b if x]
        if not a or not b: continue
        # 마지막 문장 말투 비교(가장 확실) + 원문 전부 존댓말인데 번역에 반말 섞임
        bad = None
        if a[-1] != b[-1]: bad = '끝 문장 원문 %s → 번역 %s' % ('존댓말' if a[-1] == 'P' else '반말', '존댓말' if b[-1] == 'P' else '반말')
        elif set(a) == {'P'} and 'N' in b: bad = '원문 전부 존댓말인데 번역 중간 반말'
        if bad:
            s = spk.get(k); out.append((k, '%s %s' % (s, tr_names.NAMES.get(s, '')) if s is not None else '', bad, ja.replace('\t', ' ')[:80], ko[:80]))
    out.sort()
    p = os.path.join(ROOT, 'work', 'review', 'qa_말투줄.tsv')
    with io.open(p, 'w', encoding='utf-8') as f:
        for r in out: f.write('\t'.join(r) + '\n')
    import collections
    print('원문·번역 말투 다른 줄', len(out), '->', p)
    print(collections.Counter(r[2] for r in out).most_common())
    for r in out:
        if r[0].startswith('/START_01.EVE#'): print(r)


if __name__ == '__main__':
    main()
