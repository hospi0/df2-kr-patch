# -*- coding: utf-8 -*-
""".EVE 대사 조판 — 낱말 경계 줄 나누기 + 3줄 넘으면 쪽 나누기 (2026-12-22)

창 = 18칸 × 3줄, 게임은 18칸에서 «낱말 가운데라도» 자동으로 접는다(`되|었습니다`).
⇒ 우리가 낱말 경계에 `<0D>` 를 넣는다. 3줄을 넘으면 쪽(=새 창)으로 나눈다.
⛔문장은 줄이지 않는다 — 넘치면 쪽을 늘린다(하스피 12-22).
"""
import re
W, H = 18, 3
CTRL = re.compile(r'(<[0-9A-F]{2}>)')


def clen(s):
    return len(CTRL.sub('', s))


BRK = '\x02'          # 공백 없이 줄 바꿀 수 있는 자리(부호 뒤)
PUN = '.,!?…。、！？'


def tokens(text):
    t = text.replace('<0D>', ' ')
    t = re.sub(' +', ' ', t).strip(' ')
    t = re.sub('([%s]+)(?=[^ %s<])' % (re.escape(PUN), re.escape(PUN)), '\\1' + BRK, t)
    out = []
    for w in t.split(' '):
        ps = w.split(BRK)
        for i, x in enumerate(ps):
            out.append((x, i == 0))              # (낱말, 앞에 공백이 있었나)
    return out


def lines(text):
    """글자열 -> 줄 목록 (낱말 경계·부호 뒤, 기존 `<0D>` 는 무른 공백으로 본다)"""
    out, cur = [], ''
    for w, sp in tokens(text):
        gap = 1 if sp else 0
        while clen(w) > W:                         # 18칸 넘는 낱말 = 어쩔 수 없이 자른다
            room = W - clen(cur) - (gap if cur else 0)
            if room <= 0:
                out.append(cur); cur = ''; continue
            head, w = cut(w, room)
            cur = (cur + ' ' * gap + head) if cur else head
            out.append(cur); cur = ''
        if not cur:
            cur = w
        elif clen(cur) + gap + clen(w) <= W:
            cur += ' ' * gap + w
        else:
            out.append(cur); cur = w
    if cur or not out:
        out.append(cur)
    return out


def cut(w, n):
    """제어 코드를 쪼개지 않고 앞 n 칸을 자른다"""
    k = 0; i = 0
    for p in CTRL.split(w):
        if not p: continue
        if CTRL.fullmatch(p):
            i += len(p); continue
        if k + len(p) <= n:
            k += len(p); i += len(p)
        else:
            i += n - k; break
    return w[:i], w[i:]


def pages(text, h=H):
    """-> 쪽 목록, 쪽 = `<0D>` 로 이은 줄들

    ★쪽 나눔은 «문장 끝(. ? ! …)» 에서 — 각 쪽이 h 줄 안에 들고 가장 고른 자리.
      그런 자리가 없으면 줄을 고르게 나눈다(꼬리 한 줄만 다음 쪽에 남기지 않는다
      → [[feedback_subtitle_no_orphan_page]]).
    """
    ls = lines(text)
    if len(ls) <= h:
        return ['<0D>'.join(ls)]
    t = text.replace('<0D>', ' ')
    best = None
    for m in re.finditer('[.?!…。？！]+', t):
        a, b = t[:m.end()].strip(), t[m.end():].strip()
        if not a or not b: continue
        la, lb = lines(a), lines(b)
        if len(la) <= h and len(lb) <= h:
            sc = abs(len(la) - len(lb)) * 100 + abs(clen(a) - clen(b))
            if best is None or sc < best[0]:
                best = (sc, a, b)
    if best:
        return pages(best[1], h) + pages(best[2], h)
    n = -(-len(ls) // h)                      # 쪽 수
    per = -(-len(ls) // n)
    return ['<0D>'.join(ls[i:i + per]) for i in range(0, len(ls), per)]
