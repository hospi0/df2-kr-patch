# -*- coding: utf-8 -*-
"""한글 -> Shift-JIS 코드 배정표를 만든다 -> `work/build/charmap.json`

  python tools/charmap.py

## 배정 정책 (사용자 확정, 재논의 금지)
**한자 칸(구 16~47, 2,965칸)은 통째로 한글 자원이다.** 한 칸도 자원에서 빼지 않는다
→ [[feedback_jp_kr_overwrite_all_slots]]

## ★★단, «순서»는 고른다 (2026-08-23 실기 버그)
자원에서 빼는 것과 **먼저 쓸지 나중에 쓸지**는 다른 얘기다.
번역이 안 끝난 문자열이 아직 그 한자를 가리키면 화면에 **엉뚱한 한글**이 찍힌다
(`兵士`→`兵엎`, `君主`→`뿔主`, `規模`→`측模`, `2/45城`→`2/45춘`).
→ [[feedback_reserve_fnt_slots_of_untranslated]]

그래서 칸을 이렇게 **정렬**해서 앞에서부터 채운다:
  1. **원문이 한 번도 안 쓰는 한자** (JIS 제1수준 2,965칸 중 1,418칸)
  2. 원문이 쓰는 한자 — **적게 쓰는 것부터**
음절이 1,418개를 넘으면 그때부터 2번을 먹기 시작한다(지금은 1,096개라 안 넘는다).
⇒ **자원은 여전히 2,965칸 전부**고, 다만 손해가 가장 적은 칸부터 쓴다.

## 기호 정규화
번역문에 폰트가 못 그리는 글자가 몇 개 섞여 있다. **빌드에서만** 바꾼다.
  · `ㅡ`(한글 자모 U+3161) -> `―`  ← 장음 표기로 쓰였는데 Shift-JIS 에 없다
  · `·`(U+00B7) -> `・`
  · `─`(U+2500) -> `―`
⚠️전각 기호(`　。「」…`)는 원본 폰트 구 1~2 에 이미 있으므로 **그대로 쓴다**.
"""
import io, json, os, sys, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font as F

OUT = os.path.join(ROOT, 'work', 'build', 'charmap.json')
KU_LO, KU_HI = 16, 47
FIX = {'ㅡ': '―', '·': '・', '─': '―'}


def norm(s):
    """폰트가 못 그리는 글자를 바꾼다"""
    return ''.join(FIX.get(c, c) for c in s)


CORPUS = ('eve_text.json', 'table_text.json', 'exe_msg.json',
          'exe_text.json', 'leftover.json', 'missing.json')


def jp_kanji_freq():
    """원문(추출한 것 전부)이 쓰는 한자 -> 빈도. 못 읽는 파일은 그냥 건너뛴다."""
    f = collections.Counter()
    for name in CORPUS:
        p = os.path.join(ROOT, 'work', name)
        if not os.path.exists(p):
            continue
        d = json.load(io.open(p, encoding='utf-8'))
        for r in (d if isinstance(d, list) else d.values()):
            s = r.get('ja') if isinstance(r, dict) else None
            for ch in s or '':
                if '一' <= ch <= '鿿':
                    f[ch] += 1
    return f


def slots():
    """한글을 넣을 칸 -> [(글리프색인, 구, 점)]

    ★순서 = «원문이 안 쓰는 한자» 먼저, 그 다음 «적게 쓰는 한자» 순.
    """
    out = []
    for ku in range(KU_LO, KU_HI + 1):
        for ten in range(1, 95):
            i = F.KANJI_IDX0 + (ku - KU_LO) * 94 + (ten - 1)
            if i >= F.FULL_N:
                break
            out.append((i, ku, ten))
    freq = jp_kanji_freq()
    if not freq:
        return out                       # 코퍼스가 없으면 예전 순서 그대로

    def cost(s):
        try:
            ch = kuten_to_sjis(s[1], s[2]).decode('cp932')
        except Exception:
            return 0                     # 디코드 안 되는 칸 = 아무도 안 쓴다
        return freq.get(ch, 0)
    return sorted(out, key=lambda s: (cost(s), s[0]))


def kuten_to_sjis(ku, ten):
    if ku % 2:
        s1 = (ku + 1) // 2 + 0x80
        s2 = ten + 0x3F + (1 if ten >= 64 else 0)
    else:
        s1 = ku // 2 + 0x80
        s2 = ten + 0x9E
    if s1 > 0x9F:
        s1 += 0x40
    return bytes([s1, s2])


def kr_text():
    return json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))


def syllables(kr=None):
    """번역문이 쓰는 한글 음절 — **빈도 높은 순**"""
    kr = kr if kr is not None else kr_text()
    f = collections.Counter()
    for v in kr.values():
        for c in norm(v):
            if '가' <= c <= '힣':
                f[c] += 1
    return [c for c, _ in f.most_common()]


def build(chars):
    """음절 목록 -> {글자: {'idx','ku','ten','sjis'}}"""
    sl = slots()
    if len(chars) > len(sl):
        raise SystemExit('음절 %d개 > 한자 칸 %d개' % (len(chars), len(sl)))
    out = {}
    for k, ch in enumerate(chars):
        i, ku, ten = sl[k]
        out[ch] = {'idx': i, 'ku': ku, 'ten': ten,
                   'sjis': kuten_to_sjis(ku, ten).hex().upper()}
    return out


def load():
    return json.load(io.open(OUT, encoding='utf-8'))


def encode_sjis(s, cmap):
    """번역문 -> 평문 Shift-JIS 바이트 (한글은 배정된 한자 칸 코드로)"""
    out = bytearray()
    for ch in norm(s):
        if ch in cmap:
            out += bytes.fromhex(cmap[ch]['sjis'])
        elif ch.isascii():
            out.append(ord(ch))
        else:
            out += ch.encode('cp932')
    return bytes(out)


def main():
    ch = syllables()
    cmap = build(ch)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(cmap, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    free = len(slots()) - len(jp_kanji_freq())
    print('한글 %d자 배정 (한자 칸 %d개, 원문이 안 쓰는 칸 %d개)'
          % (len(cmap), len(slots()), free))
    if len(cmap) > free:
        print('⚠️음절이 %d개 넘어 «원문이 쓰는 한자»를 %d칸 덮었다 — 미번역 화면이 깨진다'
              % (free, len(cmap) - free))
    print('-> %s' % OUT)


if __name__ == '__main__':
    main()
