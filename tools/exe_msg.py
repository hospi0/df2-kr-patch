# -*- coding: utf-8 -*-
"""실행 파일 안의 **대사·안내문**을 뽑는다 -> `work/exe_msg.json`

⚠️`tools/exe_text.py`(짧은 UI 리터럴)와 **다른 꼴**이다. 이쪽은 문장이다.

## 꼴 (실측 2026-08-22)
- **평문 Shift-JIS** 다. ⛔`.EVE` 1바이트 코덱이 «아니다» — `tools/eve.py` 로 읽으면
  `%s`(`25 73`)가 표 코드로 오독돼 글자가 뭉개진다.
- **종단자 = `0x15` 또는 `0x00`**, 항목 사이 구분자는 **`00 00 00 09`**.
- **개행은 `0x0D`**. `%s`·`%ld`·`%2d` 같은 **C 서식 문자열**이 그대로 들어 있다
  (`%sを太守に任命します。`) — 번역할 때 **서식은 그대로 옮겨야 한다**.

## ⛔헛다리 (다시 짚지 말 것)
- 「`85 A0` 로 시작한다」 — 실행파일엔 그 마커가 **없다**(`.EVE` 파일에만 있다).
- 「`0x85` 를 시작으로 잡는다」 — `0x85` 는 SJIS 선두 바이트라 **문장 한가운데**에 걸려
  「守に任命します。」처럼 앞이 잘린다 → [[feedback_regex_string_start_backtrace]]
- 정답은 **종단자에서 사슬로 잇는 것**: `종단자 → NUL/0x09 건너뛰기 → 다음 문장 시작`.
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FILES = ('/0.BIN', '/TA_MAIN.BIN', '/SPE_MAIN.BIN', '/NAI_MAIN.BIN', '/BTL_MAIN.BIN')
ENDS = (0x15, 0x00)
SKIP = (0x00, 0x09)
MAXLEN = 200


def _jp(c):
    return '\u3040' <= c <= '\u30FF' or '\u4E00' <= c <= '\u9FFF'


def ok(t):
    body = t.replace('\n', '').replace('　', '')
    if len(body) < 3:
        return False
    if not all(_jp(c) or c in '、。！？・ー…％＝：（）「」' or c.isascii() for c in body):
        return False
    return sum(1 for c in body if _jp(c)) >= 2


def spans(d):
    """[(시작, 끝)] — 종단자에서 사슬로 이어 간다."""
    out, n, i = [], len(d), 0
    while i < n:
        z = next((k for k in range(i, n) if d[k] in ENDS), -1)
        if z < 0:
            break
        a = z + 1
        while a < n and d[a] in SKIP:
            a += 1
        z2 = next((k for k in range(a, min(n, a + MAXLEN + 1)) if d[k] in ENDS), -1)
        if z2 < 0:
            i = a + 1
            continue
        if z2 - a >= 3:
            out.append((a, z2))
        i = z2
    return out


def extract(name, d):
    rows, seen = [], set()
    for a, z in spans(d):
        if a in seen:
            continue
        try:
            t = d[a:z].decode('cp932')
        except Exception:
            continue
        t = t.replace('\r', '').replace('\x0d', '\n')
        if ok(t):
            seen.add(a)
            rows.append({'file': name, 'off': a, 'max': z - a, 'ja': t})
    return rows


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from iso2048 import Iso
    b = ("F:/hospi/roms/ss roms/Dragon Force II - Kami Sarishi Daichi ni "
         "(Japan) (Rev A)/DF2_JP_2048.iso")
    J = {n: (l, s) for n, l, s in
         json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))}
    iso = Iso(b)
    rows = []
    for name in FILES:
        r = extract(name, iso.read(*J[name]))
        rows += r
        print('%-14s 대사 %4d개 / %5d자' % (name, len(r), sum(len(x['ja']) for x in r)))
    json.dump(rows, io.open(os.path.join(ROOT, 'work', 'exe_msg.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n총 %d개 / %s자 -> work/exe_msg.json'
          % (len(rows), format(sum(len(r['ja']) for r in rows), ',')))


if __name__ == '__main__':
    main()
