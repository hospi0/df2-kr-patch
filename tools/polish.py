# -*- coding: utf-8 -*-
"""번역문 조판을 **전 행에 무조건** 다듬는다 -> `my files/번역/**/*.tsv`

  python tools/polish.py            # 미리보기
  python tools/polish.py --write    # 반영

⚠️`trim.py` 는 **예산이 넘친 행만** 손댄다. 그래서 예산이 남는 행에는
  「문장부호 뒤 공백」이 그대로 남아 실기에서 조판이 엉망이었다.
  ★[[feedback_no_space_after_punct]] 는 «무조건»이다 — 이 도구가 그걸 맡는다.

## 하는 일
| # | 규칙 |
|---|---|
| 1 | **일본어 부호 → 한국어 부호**  `。`→`.`  `、`→`,`  (전각화는 빌드가 한다) |
| 2 | **문장부호 뒤 공백 삭제** (반각 ` ` 과 전각 `　` 둘 다) |
| 3 | **맨 앞 전각 들여쓰기 `　` 삭제** |
| 4 | 두 칸 이상 공백 → 한 칸 |

⛔`.EVE` 는 반각을 못 쓰므로 TSV 에는 반각으로 적고 **빌드에서 전각화**한다
   (`onebyte.to_full`: `.`→`．` `,`→`，`. ⛔`。`·`、` 로 바꾸지 않는다 — 한국어 문장에 안 어울린다).
⚠️`|` 는 줄바꿈 표기다. 그 앞뒤 공백도 지운다.
"""
import io, os, re, sys, glob, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'my files', '번역')
CTRL = re.compile(r'<[0-9A-F]{2}>')
PUNCT = '.,?!…‥」』）)"\''


def _map(s, f):
    return ''.join(p if CTRL.fullmatch(p) else f(p)
                   for p in re.split(r'(<[0-9A-F]{2}>)', s))


def polish(s, eve=True):
    """⚠️`eve=False`(평문 SJIS)면 «부호 뒤 공백»과 «앞 들여쓰기»는 남긴다 —
    거긴 공백이 **반각 6 px** 이라 자연스럽다. 전각 12 px 로 찍히는 `.EVE` 만 지운다."""
    s = _map(s, lambda t: t.replace('。', '.').replace('、', ','))
    if eve:
        s = _map(s, lambda t: re.sub(r'([%s])[ 　]+' % re.escape(PUNCT), r'\1', t))
    s = re.sub(r'[ 　]+(<0D>)', r'\1', s)
    s = re.sub(r'(<0D>)[ 　]+', r'\1', s)
    s = re.sub(r'[ 　]*\|[ 　]*', '|', s)
    if eve:
        s = re.sub(r'^[　]+', '', s)
        s = re.sub(r'^(<[0-9A-F]{2}>)[　]+', r'\1', s)
    s = _map(s, lambda t: re.sub(r'[ 　]{2,}', ' ', t))
    return s


def main():
    write = '--write' in sys.argv
    stat = collections.Counter()
    show = []
    for p in sorted(glob.glob(os.path.join(SRC, '**', '*.tsv'), recursive=True)):
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if c[0] and c[5]:
                n = polish(c[5], eve=('.EVE#' in c[0]))
                if n != c[5]:
                    stat['고침'] += 1
                    if len(show) < 8:
                        show.append((c[0], c[5][:44], n[:44]))
                    c[5] = n; hit = True
                    out.append('\t'.join(c) + '\n'); continue
            out.append(l)
        if write and hit:
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('조판을 고친 행 %d' % stat['고침'])
    for i, a, b in show:
        print('   %-24s\n      전 %s\n      후 %s' % (i, a, b))
    print('\n%s' % ('★반영했다' if write else '미리보기 — 반영하려면 --write'))


if __name__ == '__main__':
    main()
