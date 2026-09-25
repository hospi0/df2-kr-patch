# -*- coding: utf-8 -*-
"""추출한 텍스트를 «종류별 TSV» 로 뽑는다 -> `my files/추출/`

  python tools/export_tsv.py

## 열
| 열 | 뜻 |
|---|---|
| `id` | 되넣을 자리를 가리키는 열쇠. **고치지 말 것** |
| `file` | 디스크 파일 |
| `off` | 파일 안 바이트 오프셋(10진) |
| `max` | ★**예산(바이트)**. 번역문은 이 안에 들어가야 한다 |
| `ja` | 원문. **고치지 말 것** |
| `ko` | ← **여기에 번역을 적는다** |

★대사 3종(`01`·`02`·`03`)은 **30 KB 씩 잘라 같은 이름의 폴더**에 넣는다.
  머리줄은 조각마다 다시 붙는다.

## 표기 규약
- 줄바꿈은 **`|`** 로 적는다(원문의 `0x0D`/`0x0A`).
- `<XX>` 는 **제어코드·매크로**다. **그대로 옮겨야** 한다(이름 치환 등).
- `%s`·`%ld`·`%2d` 같은 **C 서식**도 그대로 옮긴다.
- 탭은 쓸 수 없다(TSV 구분자).
"""
import io, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font as F

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'my files', '추출')
NL = '|'
COLS = ('id', 'file', 'off', 'max', 'ja', 'ko')
CHUNK = 30 * 1024      # 대사 파일을 자르는 크기


FMT = re.compile(r'%(?:\d+)?(?:s|d|ld|2d|X|x)')
JUNK = {'再災', '佳欧', '斗菟', '芭吋A'}      # 눈으로 확인한 남은 잡음


def unfont(t):
    """★**폰트에 없는 글자가 있으면 게임이 못 그린다 = 진짜 텍스트가 아니다.**
    `SATURN.F12` 는 JIS 제1수준까지만 싣는다. 실행 코드 바이트가 우연히 SJIS 로
    디코드되면 제2수준 한자(莅誥豢·鑼霪靼…)가 나오는데, 그건 화면에 못 뜬다."""
    for c in t:
        if c.isascii() or c == NL:
            continue
        try:
            if F.index_of(c) is None:
                return True
        except Exception:
            return True
    return False


def junk(t):
    """서식(`%s`) 밖의 ASCII 소문자·기호는 코드 바이트다."""
    s = FMT.sub('', t)
    return (any(c.islower() for c in s if c.isascii())
            or any(c in '#$<>@^&*|~`' for c in s))


def real(t):
    return bool(t) and t not in JUNK and not unfont(t) and not junk(t)


def clean(s):
    return (s or '').replace('\t', ' ').replace('\r', '').replace('\n', NL)


def load(name):
    p = os.path.join(ROOT, 'work', name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else []


def write(fname, rows, note, split=False):
    os.makedirs(OUT, exist_ok=True)
    head = '\t'.join(COLS) + '\n'
    lines = ['\t'.join(str(r.get(c, '')) for c in COLS) + '\n' for r in rows]
    ja = sum(len(r['ja']) for r in rows)
    if not split:
        io.open(os.path.join(OUT, fname), 'w', encoding='utf-8',
                newline='\r\n').writelines([head] + lines)
        print('%-24s %6d행 / %8s자   %s' % (fname, len(rows), format(ja, ','), note))
        return len(rows), ja
    # ── 대사 파일은 30 KB 씩 잘라 «같은 이름의 폴더» 에 넣는다. 머리줄은 조각마다 다시 붙인다.
    base = fname[:-4]
    d = os.path.join(OUT, base)
    os.makedirs(d, exist_ok=True)
    for old in os.listdir(d):
        os.remove(os.path.join(d, old))
    state = {'buf': [], 'size': 0, 'n': 0}

    def flush():
        if not state['buf']:
            return
        state['n'] += 1
        io.open(os.path.join(d, '%s_%03d.tsv' % (base, state['n'])), 'w',
                encoding='utf-8', newline='\r\n').writelines([head] + state['buf'])
        state['buf'], state['size'] = [], 0

    for l in lines:
        b = len(l.encode('utf-8'))
        if state['size'] + b > CHUNK and state['buf']:
            flush()
        state['buf'].append(l); state['size'] += b
    flush()
    print('%-24s %6d행 / %8s자   -> %s/ %2d조각   %s'
          % (fname, len(rows), format(ja, ','), base, state['n'], note))
    return len(rows), ja


def main():
    eve = load('eve_text.json')
    tbl = load('table_text.json')
    exe = [r for r in load('exe_text.json') if real(r['ja'])]
    msg = [r for r in load('exe_msg.json') if real(r['ja'])]

    def mk(src, idf, budget):
        out = []
        for r in src:
            out.append({'id': idf(r), 'file': r['file'], 'off': r['off'],
                        'max': budget(r), 'ja': clean(r['ja']),
                        'en': clean(r.get('en', '')), 'ko': ''})
        return out

    total = [0, 0]

    def add(n, j):
        total[0] += n; total[1] += j

    # ── 이벤트 대사 (.EVE) — 예산은 원본 바이트 길이 그대로
    add(*write('01_대사_이벤트.tsv',
               mk([r for r in eve], lambda r: '%s#%d' % (r['file'], r['idx']), lambda r: r['len']),
               '.EVE 이벤트 스크립트', split=True))

    # ── 전투 대사
    add(*write('02_대사_전투.tsv',
               mk([r for r in tbl if 'BT_MSG' in r['file']],
                  lambda r: '%s#%d' % (r['file'], r['rec']), lambda r: r['max']),
               'BT_MSG / BT_MSGW', split=True))

    # ── 실행파일 대사·안내문
    add(*write('03_대사_실행파일.tsv',
               mk(msg, lambda r: '%s@%d' % (r['file'], r['off']), lambda r: r['max']),
               '메뉴 안내·시스템 문구 (⚠️%s 서식 보존)', split=True))

    # ── 이름표들
    for fn, files, note in (
            ('04_이름_인물.tsv', ('/DF.BIN',), '무장 200명'),
            ('05_이름_성.tsv', ('/CASTLE.BIN',), '성 95개'),
            ('06_이름_병종직업.tsv', ('/HEISYU.BIN', '/JOB.BIN'), '병종 42 · 직업 170'),
            ('07_마법.tsv', ('/MAGIC.BIN',), '마법 이름 + 대상(⚠️대상은 6 B = 한글 3자)'),
            ('08_아이템.tsv', ('/ITEM.BIN',), '이름 · 분류 · 설명 2줄')):
        rows = [r for r in tbl if r['file'] in files]
        add(*write(fn, mk(rows, lambda r: '%s#%d.%s' % (r['file'], r['rec'], r['field']),
                          lambda r: r['max']), note))

    # ── UI 리터럴 — ⚠️`exe_text` 와 `exe_msg` 는 같은 파일을 훑어 **겹친다**.
    #   ★오프셋이 «같은» 것만 빼면 안 된다. `exe_text` 항목의 대부분은 `exe_msg` 문자열
    #     «한가운데»에서 시작한 **꼬리 조각**이다(345개 중 224개).
    #     그걸 번역해 되넣으면 멀쩡한 문장을 덮어써 망가진다.
    #   ⇒ **구간에 «포함»되면 뺀다.**
    span = {}
    for r in msg:
        span.setdefault(r['file'], []).append((r['off'], r['off'] + r['max']))
    def covered(r):
        return any(a <= r['off'] < b for a, b in span.get(r['file'], ()))
    only = [r for r in exe if not covered(r)]
    add(*write('09_UI_리터럴.tsv',
               mk(only, lambda r: '%s@%d' % (r['file'], r['off']), lambda r: r['max']),
               '메뉴·국가명·상태 (03 과 겹치는 것은 뺐다)'))

    print('\n합계 %s행 / %s자  ->  %s' % (format(total[0], ','), format(total[1], ','), OUT))


if __name__ == '__main__':
    main()
