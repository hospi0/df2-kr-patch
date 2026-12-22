# -*- coding: utf-8 -*-
r"""DF2 번역 전면 검수(2026-12-22 하스피 «번역 전면 검수해») — 읽기만, 고치지 않음
  메모리 feedback_default_translation_qa 목록: 형식·토큰·이름갈림·용어갈림·말투(보고만)·폭/예산(merge_tr.check·ui_too_wide)·
  줄바꿈 이음매·한자 병기·남은 원문·조사(을/를)·부호 뒤 공백 · + 표 이름(DF/CASTLE) ↔ 대사 표기(check_roster 원리)
  입력 = 말뭉치 원문(merge_tr.corpus) + 최종 번역(work/kr_text.json) · 화자 = work/eve_speaker.json(DF.BIN rec)
  출력 = work/review/qa_<종류>.tsv + 요약"""
import os, re, sys, json, io, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import qa_common as Q, merge_tr as M, tr_names

TOK = r'<[0-9A-Fa-f]{2}>|%[-+ #0]*\d*l?[sdxXc]|\{n\}'


def load():
    cor = M.corpus(); kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    R = {}
    for k, ko in kr.items():
        if k in cor:
            R[k] = (cor[k][0].replace('|', '{n}'), ko.replace('|', '{n}'))
    return cor, kr, R


class DQA(Q.QA):
    def __init__(self, R, SP):
        super().__init__(R, TOK); self.SP = SP

    def tone(self):
        sp = collections.defaultdict(lambda: [0, 0, []])
        for i, (jp, ko) in self.R.items():
            a = self.SP.get(i)
            if a is None: continue
            body = self.plain(ko.replace('{n}', ' '))
            for m in re.finditer(r'([가-힣]+)[!?.…！？。]*(?=\s*$|[.!?！？。…]+\s)', body):
                s = m.group(1)
                if Q.POLITE.search(s): sp[a][0] += 1
                else:
                    sp[a][1] += 1
                    if len(sp[a][2]) < 6: sp[a][2].append('%s(%s)' % (i, s[-6:]))
        return [(k, '존댓말 %d · 반말 %d' % (v[0], v[1]), ','.join(v[2])) for k, v in sorted(sp.items(), key=lambda x: str(x[0]))
                if min(v[0], v[1]) >= 2 and min(v[0], v[1]) / (v[0] + v[1]) >= 0.15]


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cor, kr, R = load()
    spr = json.load(io.open(os.path.join(ROOT, 'work', 'eve_speaker.json'), encoding='utf-8'))
    SP = {k: '%d %s' % (v, tr_names.NAMES.get(v, '?')) for k, v in spr.items()}
    qa = DQA(R, SP)
    res = qa.run()
    # 폭·예산·글꼴·제어 코드(빌더와 같은 기준)
    w = []
    for k, (ja, ko) in R.items():
        ja0, b, mode = cor[k]; ko0 = kr[k]
        bad = M.check(k, ja0, ko0, b, mode)
        if M.ui_too_wide(k, ja0, ko0): bad.append('메뉴·칸 폭 넘침(원문 폭)')
        if bad: w.append((k, ' · '.join(bad), ko0))
    res['폭예산'] = w
    out = os.path.join(ROOT, 'work', 'review')
    n = Q.write(out, res)
    print('검수 줄', len(R), '->', out); [print(' %-6s %d' % kv) for kv in n.items()]


if __name__ == '__main__':
    main()
