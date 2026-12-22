# -*- coding: utf-8 -*-
"""★지워진 띄어쓰기 되살리기 (2026-12-22, 하스피 «문장 줄이지 말고 제대로»)

  python tools/restore_spaces.py          # 보고만
  python tools/restore_spaces.py --write  # work/space_restore.json 에 쓴다

`trim.py`(띄어쓰기삭제 r7·여백정리)가 예산 맞추려고 지운 공백을, 깎이기 전 번역
`my files/번역.bak/` 과 «글자 맞춤»해서 «지금 번역»에 다시 끼운다.
  · 지금 번역의 뒤 수정(이름 통일·누나 등)은 그대로 둔다 — 공백만 넣는다.
  · 부호 뒤 공백은 넣지 않는다([[feedback_no_space_after_punct]]).
  · 두 글자 사이가 옛 번역에서도 «바로 이웃»일 때만 넣는다(문장이 바뀐 곳은 손 안 댐).
"""
import csv, glob, io, json, os, re, sys, difflib
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
PUNCT = set('.,!?…。、，！？」』)〉》~―・:;')


def load(root):
    m = {}
    for p in glob.glob(os.path.join(ROOT, 'my files', root, '**', '*.tsv'), recursive=True):
        for r in csv.reader(io.open(p, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE):
            if len(r) >= 6 and r[0] != 'id':
                m[r[0]] = (r[5], p)
    return m


_K = None
def kiwi_space(cur):
    """Kiwi 가 띄어 쓰라는 자리인가 -> f(cur 의 글자 위치)"""
    global _K
    if _K is None:
        from kiwipiepy import Kiwi
        _K = Kiwi()
    s = _K.space(cur, reset_whitespace=False)
    # s 와 cur 정렬: 공백 아닌 글자 순서가 같다
    pos, k, need = {}, 0, set()
    for ch in s:
        if ch == ' ':
            need.add(k); continue
        while k < len(cur) and cur[k] == ' ': k += 1
        k += 1
    return lambda i: i in need


def restore(cur, old):
    """old 의 공백을 cur 에 끼운다 (공백 뺀 글자열로 정렬)
    ★옛 번역의 `<0D>`·`|` 줄바꿈을 trim 이 «개행빼기»로 지운 자리도 공백으로 본다."""
    old = old.replace('<0D>', '\x01').replace('|', '\x01')     # 줄바꿈 = «무른 공백»
    cs = [(i, c) for i, c in enumerate(cur) if c != ' ']
    os_ = [(i, c) for i, c in enumerate(old) if c not in ' \x01']
    a = ''.join(c for _, c in cs); b = ''.join(c for _, c in os_)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    add = set()          # cur 의 «이 글자 앞에» 공백
    soft = set()         # 줄바꿈에서 온 것 — Kiwi 가 낱말 경계라고 할 때만
    for blk in sm.get_matching_blocks():
        for t in range(1, blk.size):
            ci0, ci1 = cs[blk.a + t - 1][0], cs[blk.a + t][0]
            oi0, oi1 = os_[blk.b + t - 1][0], os_[blk.b + t][0]
            gap = old[oi0 + 1:oi1]
            if (' ' in gap or '\x01' in gap) and ' ' not in cur[ci0 + 1:ci1]:
                if cur[ci0] in PUNCT or cur[ci1] in PUNCT or '|' in (cur[ci0], cur[ci1]):
                    continue
                if cur[ci0] == '>' or cur[ci1] == '<':     # 제어 코드 옆
                    continue
                add.add(ci1)
                if ' ' not in gap: soft.add(ci1)
    if soft:
        sp = kiwi_space(cur)
        add -= {i for i in soft if not sp(i)}
    return ''.join((' ' if i in add else '') + c for i, c in enumerate(cur))


def main(write):
    cur, old = load('번역'), load('번역.bak')
    out = {}
    for k, (v, p) in cur.items():
        if k not in old or not v: continue
        r = restore(v, old[k][0])
        if r != v: out[k] = r
    print('띄어쓰기 되살린 줄 %d' % len(out))
    if write:
        json.dump(out, io.open(os.path.join(ROOT, 'work', 'space_restore.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=0)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    o = main('--write' in sys.argv)
    for k in list(o)[:0]: pass
