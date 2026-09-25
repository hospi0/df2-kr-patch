# -*- coding: utf-8 -*-
"""실행 파일 안의 UI 리터럴을 뽑는다 -> `work/exe_text.json`

대상 = `/0.BIN` `/TA_MAIN.BIN` `/SPE_MAIN.BIN` `/NAI_MAIN.BIN` `/BTL_MAIN.BIN`

## 두 가지 꼴이 섞여 있다
1. **NUL 종단 리터럴** — 대부분. 「はい/いいえ」「反乱軍」「トラッドノア」「保存が終了しました。」
2. ★**공백 패딩 고정 필드** — `BTL_MAIN` 전투 명령 12개. **12 B 칸**(내용 10 B + NUL 2)에
   전각 글자를 **반각 공백으로 가운데 맞춤**해 넣는다(`  突  撃  `).
   ⚠️NUL 종단이 아니라서 1번 방식으로는 **하나도 안 잡힌다.**

## 오탐 거르기
실행 코드 바이트가 희귀 한자로 곧잘 디코드된다(`畸稍`·`恃威`…). 그래서
- NUL 로 끝나고 **앞도 NUL** 이어야 하고,
- 전부 가나·상용한자·전각기호여야 하고,
- **가나가 하나도 없으면**(순한자) «가나가 든 리터럴 96 B 안»에 있을 때만 채택한다.
  진짜 리터럴은 **풀로 뭉쳐** 있기 때문이다.

⛔영문판과 «같은 오프셋»으로 짝짓지 말 것 — 영문판은 파일 크기가 달라져 **오프셋이 밀렸다**
  (`0.BIN` 에서 엉뚱한 짝이 나왔다).
"""
import io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FILES = ('/0.BIN', '/TA_MAIN.BIN', '/SPE_MAIN.BIN', '/NAI_MAIN.BIN', '/BTL_MAIN.BIN')
NUL = bytes(1)
# 공백 패딩 고정 필드 — (파일, 시작, 칸크기, 개수, 쓸 수 있는 바이트)
PADDED = [('/BTL_MAIN.BIN', 0x8E18, 12, 12, 10)]
NEAR = 160         # 리터럴 «풀» 판정 반경


def _kana(c):
    return '\u3040' <= c <= '\u30FF' or c in '　、。！？・ー〜（）「」【】％'


def _cjk(c):
    return '\u4E00' <= c <= '\u9FFF'


def _wide(c):
    return '\uFF01' <= c <= '\uFF5E'      # \uC804\uAC01 \uC601\uC22B\uC790 \u2014\u300C\u672C\u4F53\uFF32\uFF21\uFF2D\u300D


def nul_literals(d):
    out = []
    i, n = 0, len(d)
    while i < n - 1:
        h, l = d[i], d[i + 1]
        # \u26A0\uFE0F**\uC55E \uBC14\uC774\uD2B8\uAC00 NUL \uC774\uB77C\uACE0 \uAC00\uC815\uD558\uC9C0 \uB9D0 \uAC83.** \uC774 \uAC8C\uC784\uC758 \uBB38\uC790\uC5F4 \uD480\uC740 \uD56D\uBAA9 \uC0AC\uC774\uAC00
        #   `00 00 00 09` \uB77C\uC11C **\uBC14\uB85C \uC55E\uC774 `0x09`** \uB2E4. \uADF8 \uC870\uAC74 \uD558\uB098 \uB54C\uBB38\uC5D0 \uD654\uBA74\uC5D0 \uB728\uB294
        #   UI \uBB38\uC790\uC5F4(\u5831\u5968\u00B7\u88C5\u98FE\u00B7\u5E2B\u56E3\u691C\u7D22\u00B7\u5168\u4F53\u30DE\u30C3\u30D7\u00B7\u30C7\u30FC\u30BF\u304C\u3042\u308A\u307E\u305B\u3093\u2026)\uC744 \uD1B5\uC9F8\uB85C \uB193\uCCE4\uB2E4.
        if (0x81 <= h <= 0x9F or 0xE0 <= h <= 0xEF) and 0x40 <= l <= 0xFC and l != 0x7F:
            j = i
            while j < n - 1:
                h2, l2 = d[j], d[j + 1]
                if (0x81 <= h2 <= 0x9F or 0xE0 <= h2 <= 0xEF) and 0x40 <= l2 <= 0xFC and l2 != 0x7F:
                    j += 2
                else:
                    break
            if j < n and d[j] == 0 and j - i >= 4:
                try:
                    t = d[i:j].decode('cp932')
                except Exception:
                    t = None
                if t and all(_kana(c) or _cjk(c) or _wide(c) for c in t):
                    out.append((i, j - i, t, any(_kana(c) for c in t)))
                i = j
                continue
        i += 1
    # 순한자 리터럴(`報奨`·`師団検索`…)은 «가나 이웃» 조건으로는 못 살린다 —
    # 그런 항목은 **한자만 있는 풀에 뭉쳐** 있기 때문이다.
    # 그래서 «둘레에 후보가 여럿이면 진짜 풀» 로 본다.
    offs = [c[0] for c in out]
    keep = []
    for c in out:
        if c[3]:
            keep.append(c); continue
        near = sum(1 for o in offs if abs(o - c[0]) <= NEAR)
        if near >= 3:
            keep.append(c)
    return keep


def extract(name, data):
    rows = []
    lits = nul_literals(data)
    for k, (o, L, t, _) in enumerate(lits):
        nxt = lits[k + 1][0] if k + 1 < len(lits) else o + L + 1
        rows.append({'file': name, 'kind': 'nul', 'off': o,
                     'max': max(L, min(nxt - o - 1, 96)), 'ja': t})
    for f, base, stride, cnt, usable in PADDED:
        if f != name:
            continue
        for r in range(cnt):
            o = base + r * stride
            raw = data[o:o + usable].rstrip(b' ')
            try:
                t = raw.decode('cp932')
            except Exception:
                continue
            rows.append({'file': name, 'kind': 'pad', 'off': o, 'max': usable,
                         'ja': t.strip()})
    rows.sort(key=lambda r: r['off'])
    return rows


def main():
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
        print('%-14s 리터럴 %3d개 (NUL %3d · 공백패딩 %2d)  %s'
              % (name, len(r), sum(1 for x in r if x['kind'] == 'nul'),
                 sum(1 for x in r if x['kind'] == 'pad'),
                 ' / '.join(x['ja'] for x in r[:4])[:44]))
    json.dump(rows, io.open(os.path.join(ROOT, 'work', 'exe_text.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('\n총 %d개 / %d자 -> work/exe_text.json'
          % (len(rows), sum(len(r['ja']) for r in rows)))


if __name__ == '__main__':
    main()
