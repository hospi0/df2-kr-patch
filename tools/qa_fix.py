# -*- coding: utf-8 -*-
"""전면 검수(2026-12-22) 확실한 오류 고침 — my files/번역/*.tsv 6열 + tools/tr_*.py 문자열. 고친 목록 work/review/qa_fix_log.tsv
  · 원문 「」 를 '' 로 바꾼 줄 → 「」(원문 토큰 유지 규칙) · 받침 뒤 «를»(기병를…) → «을» · 남은 가나 · 낱말 한복판 줄바꿈
  · 이름 표기(원문에 그 가타카나가 있는 줄만): 문팔레스→문팰리스 · 도구루→도굴 · 엘레노어→엘레노아 · 헬리카덴→헤리카덴 · 붉은 숲의 탑→당
    · 고양이십자/묘십자→고양이 십자 · 무지개말→무지개 말 · 프로포즈→프러포즈(표준)
"""
import io, os, re, glob, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import merge_tr as M

GUARD = [  # (원문에 있어야 하는 것, 옛, 새)
    ('ムーンパレス', '문팔레스', '문팰리스'), ('ドグル', '도구루', '도굴'), ('エレノア', '엘레노어', '엘레노아'),
    ('ヘリカデン', '헬리카덴', '헤리카덴'), ('アカイモリノトウ', '붉은 숲의 탑', '붉은 숲의 당'),
    ('猫十字', '고양이십자', '고양이 십자'), ('猫十字', '묘십자', '고양이 십자'), ('虹の馬', '무지개말', '무지개 말'),
    ('プロポーズ', '프로포즈', '프러포즈'), ('トリスタン', 't리스탄', '트리스탄'), ('アデルバッハ様', r'(?<![가-힣])델바흐 님', '아델바흐 님'),
    ('クククク', 'クククク', '크크크크'),
]
JOSA = ['기병를', '산적를', '기계기병를', '버드맨를', '팔콘를', '검은도굴를', '도굴를']
ONE = {'/BT_MSG.BIN#815': ('어쩔 수 없|네요.', '어쩔 수|없네요.')}


def fix(i, ja, ko):
    new = ko
    if '「' in ja and '「' not in new and "'" in new:          # '…' → 「…」 (원문 「」 개수만큼)
        n = ja.count('「')
        for _ in range(n):
            new = re.sub(r"'([^']+)'", r'「\1」', new, count=1)
    for g, a, b in GUARD:
        if g in ja: new = re.sub(a, b, new)
    # 도구루→도굴 로 받침이 생긴 자리 + 원래 있던 «도굴가·도굴는·도굴와·도굴든·도굴를» 조사 맞춤
    new = re.sub(r'도굴(가|는|를|와|든|야|여|라고|라는|랑|나)(?![가-힣])', lambda m: '도굴' + {'가': '이', '는': '은', '를': '을', '와': '과', '든': '이든', '야': '이야', '여': '이여', '라고': '이라고', '라는': '이라는', '랑': '이랑', '나': '이나'}[m.group(1)], new)
    for w in JOSA:
        if w in new and not (w == '도굴를' and '검은도굴를' in new and new.count('도굴를') == new.count('검은도굴를')):
            new = new.replace(w, w[:-1] + '을')
    if i in ONE and ONE[i][0] in new: new = new.replace(*ONE[i])
    return new


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cor = M.corpus(); log = []
    write = '--write' in sys.argv
    for p in sorted(glob.glob(os.path.join(ROOT, 'my files', '번역', '**', '*.tsv'), recursive=True)):
        L = io.open(p, encoding='utf-8').read().split('\n'); ch = False
        for n, l in enumerate(L):
            c = l.split('\t')
            if len(c) < 6 or c[0] not in cor: continue
            new = fix(c[0], cor[c[0]][0], c[5])
            if new != c[5]:
                log.append((c[0], os.path.basename(p), c[5], new)); c[5] = new; L[n] = '\t'.join(c); ch = True
        if ch and write: io.open(p, 'w', encoding='utf-8').write('\n'.join(L))
    # 띄어쓰기 되살린 문장 모음(merge_tr 가 먼저 씀) — 같은 고침
    sp = os.path.join(ROOT, 'work', 'space_restore.json')
    SP = json.load(io.open(sp, encoding='utf-8')); chs = False
    for k, v in SP.items():
        if k in cor:
            new = fix(k, cor[k][0], v)
            if new != v: log.append((k, 'space_restore', v, new)); SP[k] = new; chs = True
    if chs and write: json.dump(SP, io.open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    # 표 번역(tools/tr_*.py): 받침 «를» · 이름 표기 — 문자열 통째 치환
    for p in glob.glob(os.path.join(HERE, 'tr_*.py')):
        s = io.open(p, encoding='utf-8').read(); s0 = s
        for w in JOSA: s = s.replace(w, w[:-1] + '을')
        if s != s0:
            log.append((os.path.basename(p), '표', '받침 를→을', str(sum(s0.count(w) for w in JOSA))))
            if write: io.open(p, 'w', encoding='utf-8').write(s)
    os.makedirs(os.path.join(ROOT, 'work', 'review'), exist_ok=True)
    with io.open(os.path.join(ROOT, 'work', 'review', 'qa_fix_log.tsv'), 'w', encoding='utf-8') as f:
        for r in log: f.write('\t'.join(r) + '\n')
    for r in log: print(r[0], '|', r[2][:50], '→', r[3][:50])
    print('고침', len(log), '(쓰기)' if write else '(미리보기)')


if __name__ == '__main__':
    main()
