# -*- coding: utf-8 -*-
"""**미추출 텍스트**를 찾는다 -> `work/missing.json`

  python tools/scan_missing.py

## 왜
실기에서 메뉴·라벨이 잔뜩 미번역으로 남았다(`君主`·`総武将数`·`データがありません`…).
기존 `exe_text.py` 는 **NUL 로 구분된 짧은 문자열 뭉치**를 제대로 못 잡았다.
```
NAI_MAIN@17390  武将\0入院\0捕虜\0放浪\0死亡\0君主\0Lv:%3d\0\0HP:%3d/%3d…
/0.BIN@21164    %ld.データがありません
```

## 훑는 법
파일 전체를 걸으며 **Shift-JIS 로 온전히 디코드되는 구간**을 끊어 모은다.
  · 종단은 `0x00`
  · 앞은 `0x00`·`0x09` 또는 파일 머리
  · `0x0A`·`0x0D` 는 줄바꿈이라 **문자열 안에 포함**한다(`|` 로 적는다)

## 가짜 거르기 (★없으면 코드 바이트가 텍스트로 둔갑한다)
1. **폰트에 없는 글자가 있으면 버린다** — `SATURN.F12` 는 JIS 제1수준까지만 싣는다
   → [[feedback_font_filter_kills_fake_text]]
2. 일본어(가나·한자)나 전각기호가 **하나도 없으면** 버린다(순수 ASCII 는 UI 라벨일 수 있어 남긴다)
3. 이미 코퍼스에 있는 자리(오프셋이 겹치는 것)는 뺀다
"""
import io, json, os, re, sys, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font as F

JP = os.path.join(ROOT, 'work', 'jp')
OUT = os.path.join(ROOT, 'work', 'missing.json')
NL = '|'
FILES = ('0.BIN', 'NAI_MAIN.BIN', 'SPE_MAIN.BIN', 'TA_MAIN.BIN', 'BTL_MAIN.BIN')
FMT = re.compile(r'%(?:\d+)?(?:s|d|ld|2d|3d|1d|X|x)')


def decode(raw):
    """바이트 -> 글자. 실패하면 None"""
    out = []
    i, n = 0, len(raw)
    while i < n:
        b = raw[i]
        if b in (0x0A, 0x0D):
            out.append(NL); i += 1
        elif 0x20 <= b < 0x7F:
            out.append(chr(b)); i += 1
        elif (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF) and i + 1 < n:
            try:
                out.append(raw[i:i + 2].decode('cp932'))
            except Exception:
                return None
            i += 2
        elif 0xA1 <= b <= 0xDF:
            out.append(chr(0xFF61 + b - 0xA1)); i += 1     # 반각 가타카나
        else:
            return None
    return ''.join(out)


def real(t):
    """진짜 텍스트인가 — ★조건이 느슨하면 코드 바이트가 텍스트로 둔갑한다.

    양성 대조: `予備兵士 %3d/%-3d人` · `%ld.データがありません` · `副官` · `総武将数`
    음성 대조: `康n` · `=腺9` · `dゃ` 처럼 **일본어가 한 글자뿐인** 조각
    ⇒ 판정은 «일본어 글자가 **3개 이상 연달아**» 나오는가로 한다.
    (2 로 두면 `紳ヒ`·`疎賭` 같은 코드 바이트 조합이 대량으로 새어 든다.)
    """
    if not t or len(t.strip()) < 2:
        return False
    for c in t:
        if c.isascii() or c == NL:
            continue
        try:
            if F.index_of(c) is None and not ('｡' <= c <= 'ﾟ'):
                return False
        except Exception:
            return False
    body = FMT.sub('', t)
    run = best = 0
    for c in body:
        if ('぀' <= c <= 'ヿ') or ('一' <= c <= '鿿') or c in '　、。「」【】・ー':
            run += 1; best = max(best, run)
        else:
            run = 0
    return best >= 3


def taken():
    """이미 코퍼스가 잡은 **시작 오프셋** — ⚠️«구간»으로 빼면 안 된다.
    기존 항목의 `max` 가 실제보다 넓어서, 그 안에 든 진짜 미추출 문자열까지
    통째로 걸러졌다(`君主`·`データがありません` 이 그렇게 사라졌다)."""
    sp = collections.defaultdict(set)
    for name in ('exe_msg.json', 'exe_text.json'):
        p = os.path.join(ROOT, 'work', name)
        if not os.path.exists(p):
            continue
        for r in json.load(io.open(p, encoding='utf-8')):
            sp[r['file'].lstrip('/')].add(r['off'])
    return sp


def scan(fname, sp):
    """★NUL 만으로 끊으면 안 된다 — 제어 바이트가 앞에 붙은 문자열이 많다.
    (`\x06\x06\x0bd予備兵士 %3d/%-3d人`, `\x06\x01S\x04%ld.データがありません`)
    ⇒ **디코드할 수 없는 바이트를 만나면 거기서 끊고** 지금까지 모은 걸 평가한다."""
    d = open(os.path.join(JP, fname), 'rb').read()
    out = []
    i, n = 0, len(d)
    start, buf = None, []
    def flush(end):
        if start is None or not buf:
            return
        t = ''.join(buf)
        if real(t) and start not in sp.get(fname, ()):
            out.append({'file': '/' + fname, 'off': start, 'max': end - start, 'ja': t})
    while i < n:
        b = d[i]
        if b in (0x0A, 0x0D):
            if start is None:
                start = i
            buf.append(NL); i += 1; continue
        if 0x20 <= b < 0x7F:
            if start is None:
                start = i
            buf.append(chr(b)); i += 1; continue
        if 0xA1 <= b <= 0xDF:
            if start is None:
                start = i
            buf.append(chr(0xFF61 + b - 0xA1)); i += 1; continue
        if (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF) and i + 1 < n:
            try:
                c = d[i:i + 2].decode('cp932')
            except Exception:
                flush(i); start, buf = None, []
                i += 1; continue
            if start is None:
                start = i
            buf.append(c); i += 2; continue
        flush(i); start, buf = None, []
        i += 1
    flush(n)
    return out


def main():
    sp = taken()
    rows = []
    for f in FILES:
        p = os.path.join(JP, f)
        if not os.path.exists(p):
            continue
        r = scan(f, sp)
        rows += r
        print('%-16s 미추출 %4d개' % (f, len(r)))
    json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n합계 %d개 / %s자 -> %s'
          % (len(rows), format(sum(len(r['ja']) for r in rows), ','), OUT))
    for r in rows[:14]:
        print('   %-16s @%-7d %s' % (r['file'], r['off'], r['ja'][:44]))


if __name__ == '__main__':
    main()
