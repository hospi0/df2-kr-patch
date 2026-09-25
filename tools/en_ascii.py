# -*- coding: utf-8 -*-
"""기술·마법명을 **영문판 ASCII 표기**로 바꾼다 -> `work/en_ascii.json`

  python tools/en_ascii.py

## 왜 영문인가
이 이름들은 `BTL_MAIN.BIN` 에 **반각 1바이트**로 저장되고 화면엔 **전각으로** 그려진다.
1바이트 코드가 `0xA1~0xDF` **63개**뿐이라 한글로 쓰면 «고유 음절 63자»가 상한이다.
기술·마법명 60개까지 한글로 넣으면 그 상한을 넘어 병종명과 코드가 충돌한다.
⇒ **기술·마법명은 영문판 표기를 그대로 쓰고, 63칸은 병종명·인물명 한글에 남긴다.**

## 대응은 «순서»로 잡는다
파일 크기가 달라(영문 157,032 / 일문 157,240) 오프셋이 어긋나므로 매칭은 순서로 한다.
  · 일문: `0x00` 또는 `0x09` 다음에 오는 반각 가타카나 덩어리
  · 영문: 같은 자리의 ASCII 덩어리. **앞에 전투 명령 11개(`Surround`…`Attack`)가
    더 있으므로 그만큼 건너뛴다.**
검산 = 두 목록 개수가 **60개로 일치**해야 한다.

## 길이
필드 여유는 «이름 + 뒤따르는 NUL» 까지다(중앙값 11 B). 영문이 그걸 넘는 건 하나뿐이라
`OVERRIDE` 로 줄인다.
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
JP = os.path.join(ROOT, 'work', 'jp', 'BTL_MAIN.BIN')
EN = os.path.join(ROOT, 'work', 'en', 'BTL_MAIN.BIN')
OUT = os.path.join(ROOT, 'work', 'en_ascii.json')
KANA = set(range(0xA1, 0xE0))
LO, HI = 36000, 40000
SKIP_EN = 11                     # 영문판 앞쪽 전투 명령(Surround…Attack)
OVERRIDE = {'Hailstorm': 'Hailstom'}      # 여유 8 B 인데 9자


def half(x):
    return ''.join(chr(0xFF61 + c - 0xA1) if c in KANA else (chr(c) if 0x20 <= c < 0x80 else '')
                   for c in x)


def jscan(d):
    out = []
    i = LO
    while i < HI:
        if d[i] in KANA and d[i - 1] in (0, 0x09):
            k = i
            while k < HI and (d[k] in KANA or d[k] == 0x20):
                k += 1
            if k < HI and d[k] == 0 and sum(1 for c in d[i:k] if c in KANA) >= 2:
                z = k
                while z < HI and d[z] == 0:
                    z += 1
                out.append({'off': i, 'len': k - i, 'cap': z - i, 'ja': half(d[i:k]).strip()})
            i = k
        else:
            i += 1
    return out


def escan(d):
    out = []
    i = LO
    while i < HI:
        if 0x41 <= d[i] < 0x7B and d[i - 1] in (0, 0x09):
            k = i
            while k < HI and 0x20 <= d[k] < 0x7F:
                k += 1
            if k < HI and d[k] == 0 and k - i >= 3:
                out.append(bytes(d[i:k]).decode('ascii').strip())
            i = k
        else:
            i += 1
    return out


def build():
    j = open(JP, 'rb').read()
    e = open(EN, 'rb').read()
    J = jscan(j)
    E = escan(e)[SKIP_EN:]
    if len(J) != len(E):
        raise SystemExit('개수 불일치: 일문 %d / 영문 %d' % (len(J), len(E)))
    rows, over = [], []
    for a, b in zip(J, E):
        b = OVERRIDE.get(b, b)
        if len(b) > a['cap']:
            over.append((a['ja'], b, a['cap']))
        rows.append({'off': a['off'], 'cap': a['cap'], 'ja': a['ja'], 'en': b})
    return rows, over


def main():
    rows, over = build()
    json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('기술·마법명 %d개 -> %s' % (len(rows), OUT))
    for r in rows[:6]:
        print('   %-14s -> %-12s (여유 %d B)' % (r['ja'], r['en'], r['cap']))
    if over:
        print('\n★여유 초과 %d개' % len(over))
        for x in over:
            print('   %-14s -> %s (%d자 > %d B)' % (x[0], x[1], len(x[1]), x[2]))


if __name__ == '__main__':
    main()
