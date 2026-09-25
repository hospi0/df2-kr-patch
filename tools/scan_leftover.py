# -*- coding: utf-8 -*-
"""빌드 결과에 **아직 일본어로 남아 있는** 문자열을 찾는다.

  python tools/scan_leftover.py [--eve] [--all]

## 왜 필요한가
한글은 «한자 칸»에 들어간다. 그래서 번역이 안 된 문자열이 그 한자를 아직 가리키면
화면에 **엉뚱한 한글**이 찍힌다 (`兵士` -> `兵엎`, `規模` -> `측模`).
→ [[feedback_reserve_fnt_slots_of_untranslated]]

검출은 «원본 ↔ 빌드 바이트 차분»으로 한다 → [[feedback_untranslated_detector_byte_diff]].
**바뀌지 않은 구간**에 남은 일본어만 본다.

## 오탐 거르기
`.EVE`·실행파일은 바이트코드라 코드 바이트가 우연히 SJIS 로 디코드된다.
  · **폰트 필터** — `SATURN.F12` 에 없는 글자가 하나라도 있으면 가짜
  · **연속 3자 이상**
  · 가나 또는 «표에 실린 한자»만
"""
import io, json, os, sys, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font as F
import charmap as C

JP = os.path.join(ROOT, 'work', 'jp')
BUILD = os.path.join(ROOT, 'work', 'build')


def is_jp(ch):
    """폰트에 실린 «본문 글자»인가 (가나·한자·전각기호)"""
    o = ord(ch)
    if 0x3040 <= o <= 0x30FF:
        return True                                  # 가나
    if 0x4E00 <= o <= 0x9FFF:
        return F.index_of(ch) is not None            # 제1수준 한자만
    return False


def runs(data, same, minlen=3):
    """바뀌지 않은 구간의 SJIS 연속 일본어 런 -> [(off, 글자열)]"""
    out = []
    i, cur, start = 0, '', None
    n = len(data)
    while i < n - 1:
        x = data[i]
        ok = False
        if (0x81 <= x <= 0x9F or 0xE0 <= x <= 0xEF) and same[i] and same[i + 1]:
            try:
                ch = data[i:i + 2].decode('cp932')
            except Exception:
                ch = None
            if ch and is_jp(ch):
                if start is None:
                    start = i
                cur += ch
                i += 2
                ok = True
        if not ok:
            if start is not None and len(cur) >= minlen:
                out.append((start, cur))
            cur, start = '', None
            i += 2 if (0x81 <= x <= 0x9F or 0xE0 <= x <= 0xEF) else 1
    if start is not None and len(cur) >= minlen:
        out.append((start, cur))
    return out


def main(argv):
    eve = '--eve' in argv or '--all' in argv
    cmap = C.load()
    taken = {bytes.fromhex(v['sjis']).decode('cp932'): k for k, v in cmap.items()}
    rows, kanji = [], collections.Counter()
    for fn in sorted(os.listdir(BUILD)):
        p1, p2 = os.path.join(JP, fn), os.path.join(BUILD, fn)
        if fn == 'SATURN.F12' or fn.endswith('.json') or not os.path.exists(p1):
            continue
        if fn.endswith('.EVE') and not eve:
            continue
        a = open(p1, 'rb').read()
        b = open(p2, 'rb').read()
        same = bytes(1 if x == y else 0 for x, y in zip(a, b))
        for off, s in runs(a, same):
            bad = ''.join(taken.get(c, '') for c in s)
            rows.append({'file': '/' + fn, 'off': off, 'ja': s, 'shown': bad})
            for c in s:
                if c in taken:
                    kanji[c] += 1
    json.dump(rows, io.open(os.path.join(ROOT, 'work', 'leftover.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('남은 일본어 런 %d개 / 한글로 덮인 한자 %d종' % (len(rows), len(kanji)))
    for r in rows[:200]:
        mark = '  ★' if r['shown'] else '    '
        print('%s%-18s %7d  %s' % (mark, r['file'], r['off'], r['ja']))


if __name__ == '__main__':
    main(sys.argv[1:])
