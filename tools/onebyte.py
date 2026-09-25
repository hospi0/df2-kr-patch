# -*- coding: utf-8 -*-
"""`.EVE` 1바이트 사용자표 128칸을 **한글용으로 재배정**한다 -> `work/onebyte.json`

  python tools/onebyte.py

## 왜 필요한가
`.EVE` 는 코드 `0x40~0x7F`(표 A) · `0xA0~0xDF`(표 B) 를 **1바이트로 전각 한 글자**에
대응시킨다. 원본은 이 128칸에 `！？女…でをが…` 같은 **일본어 빈출 글자**를 넣어
문장을 줄였다(일본어 본문 1.23 B/자).

⚠️**`.EVE` 에는 반각 ASCII 를 쓸 수 없다** — `0x00~0x3F` 가 전부 제어코드다.
   그래서 한글·기호·공백·마침표까지 «전부» 2바이트이거나 이 표에 들어가거나 둘 중 하나다.
⇒ 128칸을 한글 빈출 음절로 바꾸지 않으면 번역문이 원본의 **1.6배**가 되어 전부 넘친다.

## 고르는 법
- 기준은 **번역문 전체 빈도**다(탐욕적 「초과 감소량」 최적화도 재 보았지만,
  현재 번역분에만 과적합되고 이득은 1,635→1,505행뿐이라 쓰지 않는다).
- ⚠️`　`(전각 공백)·` `(공백)·`.`·`,`·`？`·`！`·`「」` 처럼 **글자가 아닌 것**도
  똑같이 한 칸을 먹는다. 대사 앞머리 `　` 은 거의 모든 문장에 있어 반드시 넣는다.

## 쓰는 곳
- `tools/merge_tr.py` — 예산 검사
- 폰트 빌드 / `.EVE` 재삽입 — 같은 파일을 읽어 «같은 배정»을 쓴다
  ★[[feedback_snapshot_charmap_with_build]] 배정표는 빌드마다 파일로 남긴다.
- ⚠️표 사본이 **셋**이다(`NAI_MAIN`·`SPE_MAIN`·`TA_MAIN`) → `tools/eve.py` COPIES.
"""
import io, json, os, re, sys, glob, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'onebyte.json')
CTRL = re.compile(r'<[0-9A-F]{2}>')
N_A = N_B = 64


def to_full(s):
    """★`.EVE` 전용 — 반각 ASCII 를 전각으로 바꾼다.

    ⚠️`.EVE` 는 코드 `0x00~0x3F` 가 전부 «제어코드»라 **반각을 넣을 자리가 없다**.
      쓸 수 있는 건 1바이트 사용자표(전각 한 글자) 아니면 Shift-JIS 2바이트뿐이다.
    ★바이트로는 «공짜»다 — `.` 도 `。` 도 표에 한 칸이면 똑같이 1 B.
      달라지는 건 **화면 폭**(반각 6 px → 전각 12 px)뿐이다.
    ⇒ 그래서 번역 TSV 는 건드리지 않고 **빌드에서만** 바꾼다.
    """
    out = []
    for ch in s:
        o = ord(ch)
        if ch == ' ':
            out.append('　')
        elif ch == '.':
            out.append('．')          # ⛔`。`(일본어 마침표) 아님 — 한국어 문장에 안 어울린다
        elif ch == ',':
            out.append('，')          # ⛔`、` 아님
        elif 0x21 <= o <= 0x7E:
            out.append(chr(o + 0xFEE0))      # ！？（）０-９ 등 전각 대응
        else:
            out.append(ch)
    return ''.join(out)


def eve_norm(s):
    """`<XX>` 제어코드는 그대로 두고 나머지만 전각화"""
    return ''.join(p if CTRL.fullmatch(p) else to_full(p)
                   for p in re.split(r'(<[0-9A-F]{2}>)', s))


def ko_rows():
    """번역 TSV 에서 `.EVE` 행의 번역문만 모은다 (id 가 `#` 를 쓰고 `.EVE` 인 것)"""
    out = []
    for p in sorted(glob.glob(os.path.join(SRC, '**', '*.tsv'), recursive=True)):
        for l in list(io.open(p, encoding='utf-8'))[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if c[0] and c[5] and '.EVE#' in c[0]:
                out.append(eve_norm(c[5]))   # ★배정은 «전각화한 뒤» 문자로 센다
    return out


def freq(texts):
    f = collections.Counter()
    for t in texts:
        f.update(ch for ch in CTRL.sub('', t))
    return f


def build(texts=None):
    """빈도 상위 128자 -> {'A': [64자], 'B': [64자]}"""
    f = freq(texts if texts is not None else ko_rows())
    top = [c for c, _ in f.most_common(N_A + N_B)]
    top += [''] * (N_A + N_B - len(top))
    return {'A': top[:N_A], 'B': top[N_A:], 'freq': f.most_common(400)}


def load():
    """배정된 128자 집합 (없으면 빈 집합)"""
    if not os.path.exists(OUT):
        return set()
    d = json.load(io.open(OUT, encoding='utf-8'))
    return set(c for c in d['A'] + d['B'] if c)


def nbytes(s, one):
    """`.EVE` 바이트 수 — 표에 있으면 1 B, 없으면 2 B, `<XX>` 제어코드는 1 B"""
    n = 0
    for ch in CTRL.sub('\x01', s):
        n += 1 if (ch == '\x01' or ch in one) else 2
    return n


def main():
    texts = ko_rows()
    d = build(texts)
    f = freq(texts)                      # ⚠️`d['freq']` 는 상위 400개뿐 — 통계는 원본으로
    tot = sum(f.values())
    one = set(c for c in d['A'] + d['B'] if c)
    cov = sum(f[c] for c in one)
    json.dump(d, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('번역문 %s행 / %s자 / 고유 %d자' % (format(len(texts), ','), format(tot, ','), len(f)))
    print('128칸 커버율 %.1f%%' % (100.0 * cov / tot))
    print('표 A:', ''.join(d['A']))
    print('표 B:', ''.join(d['B']))
    print('-> %s' % OUT)


if __name__ == '__main__':
    main()
