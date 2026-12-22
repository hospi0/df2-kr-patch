# -*- coding: utf-8 -*-
"""예산을 넘은 번역문을 **규칙대로** 다듬는다 -> `my files/번역/**/*.tsv` 갱신

  python tools/trim.py            # 미리보기만
  python tools/trim.py --write    # 실제로 고친다 (원본은 `my files/번역.bak/` 에 남긴다)

## 다듬는 순서 (★[[feedback_no_space_after_punct]])
넘친 만큼만, **위에서부터 차례로** 적용하고 예산 안에 들면 즉시 멈춘다.

| # | 규칙 | 왜 |
|---|---|---|
| 1 | **문장부호 뒤 공백 삭제** (`. ` `, ` `? ` `! ` `… ` `」 ` `) `) | 전각 고정폭이라 공백이 한 칸을 통째로 먹는다 |
| 2 | **군더더기 문장부호 줄이기** (`...`·`……`→`…` / `….`→`…` / `!!`→`!` / `,,`→`,`) | 뜻이 안 변한다 |
| 3 | **맨 끝 마침표 삭제** | 삭제 우선순위 1순위. ⚠️`？`·`！` 는 **어조**라 지우지 않는다 |
| 4 | **조판 여백 정리** (`<0D>` 앞뒤 공백, 두 칸 이상 공백) | 눈에 안 띈다 |

⛔여기까지로 안 되면 **손대지 않고 남긴다**. 의미를 줄이는 건 사람이 승인할 일이다.
⛔`　`(원문 앞머리 전각 공백)은 건드리지 않는다 — 원문 조판이다.

## 예산 재는 법
`.EVE` 는 `onebyte.eve_norm` 으로 전각화한 뒤 1바이트 표 기준으로 잰다(→ `merge_tr.check`).
⚠️공백을 지우면 1바이트 표의 «빈도»가 바뀐다. 고친 뒤 `tools/onebyte.py` 를 다시 돌릴 것.
"""
import io, os, re, sys, glob, shutil, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M
import onebyte as O

SRC = M.SRC
BAK = os.path.join(ROOT, 'my files', '번역.bak')
CTRL = re.compile(r'<[0-9A-F]{2}>')
PUNCT = '.,?!…」』）)'


def _parts(s):
    """`<XX>` 를 보호하며 [글자토막, 제어토막, ...] 로 쪼갠다"""
    return re.split(r'(<[0-9A-F]{2}>)', s)


def _map(s, f):
    return ''.join(p if CTRL.fullmatch(p) else f(p) for p in _parts(s))


def r1(s):
    """문장부호 뒤 공백 삭제"""
    return _map(s, lambda t: re.sub(r'([%s]) +' % re.escape(PUNCT), r'\1', t))


def r2(s):
    """군더더기 문장부호 줄이기"""
    def f(t):
        t = re.sub(r'\.{2,}', '…', t)
        t = re.sub(r'…{2,}', '…', t)
        t = re.sub(r'…\.', '…', t)
        t = re.sub(r'\.…', '…', t)
        t = re.sub(r'!{2,}', '!', t)
        t = re.sub(r'\?{2,}', '?', t)
        t = re.sub(r',{2,}', ',', t)
        return t
    return _map(s, f)


def r3(s):
    """맨 끝 마침표 삭제 — ⚠️`?`·`!` 는 어조라 남긴다"""
    out, done = [], False
    for p in reversed(_parts(s)):
        if not done and not CTRL.fullmatch(p) and p.rstrip().endswith('.'):
            p = p.rstrip()[:-1]
            done = True
        out.append(p)
    return ''.join(reversed(out))


def r4(s):
    """조판 여백 정리 — `<0D>` 앞뒤 공백, 두 칸 이상 공백"""
    s = re.sub(r' +(<0D>)', r'\1', s)
    s = re.sub(r'(<0D>) +', r'\1', s)
    return _map(s, lambda t: re.sub(r'  +', ' ', t))


def r5(s):
    """★창을 넘을 때 `<0D>` 를 뒤에서부터 뺀다.

    게임이 **폭 18자로 자동 줄바꿈**하므로(→ `merge_tr.eve_lines`), 원문의 `<0D>` 는
    «강제 개행»일 뿐이다. 빼면 뒷줄이 앞줄의 남은 칸을 채워 **줄 수가 줄고 1 B 도 준다**.
    ⚠️`<0D>` 뒤의 `　`(들여쓰기)는 남겨 둔다 — 합쳐진 자리에서 낱말 구분이 된다.
    """
    p = s.rsplit('<0D>', 1)
    return p[0] + p[1] if len(p) == 2 else s


JOSA = ('을', '를', '이', '가', '은', '는', '에', '의', '로', '으로', '와', '과',
        '도', '만', '서', '께', '에게', '에서', '한테', '까지', '부터', '보다')


# ⛔쉼표·마침표 «삭제» 규칙은 두지 않는다.
#   앞 규칙(`r1`)이 이미 «부호 뒤 공백»을 지운 뒤라, 부호까지 지우면 어절이 붙는다
#   (`%s님,힘을` -> `%s님힘을`). 1 B 를 벌자고 읽기를 망치는 거래다.
#   그런 행은 규칙이 아니라 **문장을 고쳐야** 한다.


def r7(s):
    """★띄어쓰기 하나 삭제 — **가장 덜 어색한 자리**부터

    점수가 낮은 자리를 고른다.
      · 앞 어절이 **조사로 끝나면 +100** (`힘을 보태` 를 붙이면 읽기 나쁘다)
      · 나머지는 **양옆 어절 길이 합** (`성 명령`→`성명령` 처럼 짧은 쪽이 자연스럽다)
    ⛔`　`(원문 앞머리 전각 공백)과 `<XX>` 는 건드리지 않는다.
    """
    seg = re.split(r'(<[0-9A-F]{2}>)', s)
    best = None
    for k, t in enumerate(seg):
        if CTRL.fullmatch(t):
            continue
        for m in re.finditer(r'(?<=\S) (?=\S)', t):
            i = m.start()
            a = t[:i].split(' ')[-1]
            b = t[i + 1:].split(' ')[0]
            sc = len(a) + len(b) + (100 if a.endswith(JOSA) else 0)
            if best is None or sc < best[0]:
                best = (sc, k, i)
    if best is None:
        return s
    _, k, i = best
    seg[k] = seg[k][:i] + seg[k][i + 1:]
    return ''.join(seg)


RULES = [('부호뒤공백', r1), ('부호줄이기', r2), ('끝마침표', r3), ('여백정리', r4),
         ('개행빼기', r5), ('개행빼기', r5)]
# ⛔⛔2026-12-22 «띄어쓰기삭제(r7)» 규칙 제거 — 허락 없이 띄어쓰기를 빼서 7,412줄이 붙어 버렸다
#   (하스피 «지금부터내정을시행하겠습니다»). [[feedback_never_strip_spaces]]
#   .EVE 는 이제 예산이 없다(파일 다시 짜기). 넘치면 문장이 아니라 «자리»를 늘린다.
# ⛔여기서 멈춘다 — 더 지우면 읽을 수 없게 된다. 세 개 이상 필요한 행은 **문장을 고쳐야** 한다.
# ⛔«맞춤법 축약» 규칙은 두지 않는다 — 문맥을 모르고 치환해 말을 깨뜨린다
#   (`영혼으로부터`->`영혼으에서`, `것이라면`->`게라면`). 2026-08-24 실패.


def fit(ja, ko, budget, mode):
    """규칙을 차례로 걸어 «예산·창» 둘 다 안에 넣는다 -> (결과, [적용한 규칙])

    ★끝내 못 넣으면 **원문 그대로 돌려준다**. 반쯤 지운 채로 남기면
      `저기…동료가되어주지않으시겠어요…?` 처럼 읽지도 못하는데 여전히 넘친다.
      그런 행은 손으로 문장을 고쳐야 하므로 **온전한 상태로** 남겨야 한다.
    """
    orig, used = ko, []
    for name, f in RULES:
        if not M.check('', ja, ko, budget, mode):
            return ko, used
        n = f(ko)
        if n != ko:
            ko, _ = n, used.append(name)
    if M.check('', ja, ko, budget, mode):
        return orig, []
    return ko, used


def main():
    write = '--write' in sys.argv
    cor = M.corpus()
    stat = collections.Counter()
    show = []
    files = sorted(glob.glob(os.path.join(SRC, '**', '*.tsv'), recursive=True))
    for p in files:
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if not c[0] or not c[5] or c[0] not in cor:
                out.append(l); continue
            ja, budget, mode = cor[c[0]]
            before = M.check(c[0], ja, c[5], budget, mode)
            if not any(x[0] in '예창' for x in before):
                out.append(l); continue
            stat['초과'] += 1
            ko, used = fit(ja, c[5], budget, mode)
            after = M.check(c[0], ja, ko, budget, mode)
            ok = not any(x[0] in '예창' for x in after)
            stat['해결' if ok else '남음'] += 1
            for u in used:
                stat[u] += 1
            if ko != c[5]:
                hit = True
                c[5] = ko
                out.append('\t'.join(c) + '\n')
                if len(show) < 12:
                    show.append((c[0], ok, ko))
            else:
                out.append(l)
        if write and hit:
            rel = os.path.relpath(p, SRC)
            b = os.path.join(BAK, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            if not os.path.exists(b):
                shutil.copy2(p, b)
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('초과 %d행 -> 해결 %d / 남음 %d' % (stat['초과'], stat['해결'], stat['남음']))
    print('적용한 규칙:', ', '.join('%s %d' % (n, stat[n]) for n, _ in RULES if stat[n]))
    for i, ok, ko in show:
        print('   %s %-26s %s' % ('✅' if ok else '⚠️', i, ko[:44]))
    print('\n%s' % ('★고쳐 썼다 (원본 -> my files/번역.bak/)' if write else '미리보기만 — 고치려면 --write'))


if __name__ == '__main__':
    main()
