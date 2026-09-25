# -*- coding: utf-8 -*-
"""`DVE ` 압축 코덱 역공학 — 압축본↔평문 «기지 짝»으로 문법을 캔다

  python tools/dve_solve.py            # 정렬 결과

## 가진 짝 (전부 실기 VRAM 에서 뜬 «정확한» 해제본)
| 멤버 | 압축 | 해제 | 평문 출처 |
|---|---|---|---|
| `DF2_NEWG.CHM #3` | 748 B | 2,048 B | 지도.state VDP1 0x0C600 |
| `DF2_NEWG.CHM #1` | 4,408 B | 8,960 B | 지도.state VDP1 0x08000 |
| `DF2_SPEE.CHM #7` | 3,032 B | 8,192 B | 전투.state VDP1 0x6D550 |

## 이미 아는 것
* 리터럴 옵코드는 `0x00~0x3F` = «그 뒤 N 바이트 그대로»
  (영문패치가 전부 리터럴로 다시 넣었다 → `tools/dve.py`)
* 압축본 첫 `81 00` 이 **0 을 258개** 낸다 (= 4줄 + 2 B)

## 하는 일
압축 바이트열 안에서 «평문과 그대로 일치하는 구간»을 찾아 리터럴 자리를 확정하고,
그 사이에 낀 제어 바이트와 그때 나온 출력(반복·참조)을 짝지어 표로 낸다.
"""
import os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def align(comp, plain, minlit=3):
    """(압축위치, 출력위치, 리터럴길이) 목록 — 탐욕적"""
    out, ci, pi = [], 0, 0
    while ci < len(comp) and pi < len(plain):
        # 지금 압축 위치에서 평문과 곧바로 이어지는가?
        n = 0
        while (ci + n < len(comp) and pi + n < len(plain)
               and comp[ci + n] == plain[pi + n]):
            n += 1
        if n >= minlit:
            out.append((ci, pi, n)); ci += n; pi += n
            continue
        # 아니면 제어 바이트로 보고 한 칸 밀되, 평문 쪽에서 다음 리터럴 자리를 찾는다
        best = None
        for dc in range(1, 6):
            for dp in range(0, 600):
                m = 0
                while (ci + dc + m < len(comp) and pi + dp + m < len(plain)
                       and comp[ci + dc + m] == plain[pi + dp + m]):
                    m += 1
                if m >= minlit + 2:
                    best = (dc, dp, m); break
            if best:
                break
        if not best:
            break
        dc, dp, m = best
        out.append(('CTL', comp[ci:ci + dc].hex(' '), '출력 %d B' % dp,
                    plain[pi:pi + dp][:12].hex(' ')))
        ci += dc; pi += dp
    return out


def main():
    c = open(os.path.join(ROOT, 'work', 'dve3', 'n3_comp.bin'), 'rb').read()
    p = open(os.path.join(ROOT, 'work', 'dve3', 'n3_plain.bin'), 'rb').read()
    r = align(c, p)
    lit = ctl = 0
    for x in r[:60]:
        if x[0] == 'CTL':
            ctl += 1
            print('   제어 [%s]  -> %s   %s' % (x[1], x[2], x[3]))
        else:
            lit += 1
            print('리터럴 c@%-4d p@%-5d %d B' % x)
    print('\n리터럴 %d / 제어 %d  (총 %d 항목)' % (lit, ctl, len(r)))


if __name__ == '__main__':
    main()
