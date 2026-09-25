# -*- coding: utf-8 -*-
"""한글 글리프를 `/SATURN.F12` 의 **한자 칸**에 채워 넣는다.

  python tools/build_font.py            # 코퍼스에서 필요한 음절을 뽑아 빌드
  python tools/build_font.py --demo     # 표본 음절로 시험 렌더만

## 슬롯 정책 (사용자 확정)
- **한자 칸(구 16~47, 2,965칸)은 통째로 한글 자원이다.**
  ⛔「원문에서 안 쓰는 한자 칸 후보」를 고르는 짓을 하지 말 것 — 한자는 전부 한글로 바뀐다
  → [[feedback_jp_kr_overwrite_all_slots]]
- **기호·영숫자·가나(구 1~5, 470칸)는 일단 그대로 둔다.** 필요할 때만 손댄다.

## 글자를 어떻게 «쓰나»
게임은 글자를 Shift-JIS 2바이트로 읽어 구점 산술로 글리프 칸을 찾는다(`tools/font.py`).
그러니 한글을 넣은 칸의 **원래 한자의 SJIS 코드**를 적으면 그 자리에 한글이 찍힌다.
배정표(`work/charmap.json`)가 «한글 -> SJIS 바이트»를 담는다.
★배정표는 **빌드마다 파일로 남긴다** — 음절 하나만 늘어도 배정이 통째로 밀린다
  → [[feedback_snapshot_charmap_with_build]]

## 글리프 원본
`Galmuri11.bdf` 를 **BDF 로 직독**한다(TTF 래스터라이즈 금지 → [[feedback_pixel_font_use_bdf_not_ttf]]).
한글은 11×11 이고 `cell=12, shift_y=-2` 로 12×12 칸에 딱 맞는다(위 1픽셀 여백).
"""
import io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bdf
import font as F

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
BDF = r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri11.bdf'
CELL, SHIFT_Y = 12, -2
KU_LO, KU_HI = 16, 47          # 한자 구 — 전부 한글 자원
POOL = 2965                    # 구 16~47 의 칸 수 (제1수준 한자)


def slots():
    """한글을 넣을 칸 목록 -> [(글리프색인, 구, 점)] (구점 순서)"""
    out = []
    for ku in range(KU_LO, KU_HI + 1):
        for ten in range(1, 95):
            i = F.KANJI_IDX0 + (ku - KU_LO) * 94 + (ten - 1)
            if i >= F.FULL_N:
                break
            out.append((i, ku, ten))
    return out


def kuten_to_sjis(ku, ten):
    """구점 -> Shift-JIS 2바이트"""
    if ku % 2:
        s1 = (ku + 1) // 2 + 0x80
        s2 = ten + 0x3F + (1 if ten >= 64 else 0)
    else:
        s1 = ku // 2 + 0x80
        s2 = ten + 0x9E
    if s1 > 0x9F:
        s1 += 0x40
    return bytes([s1, s2])


def build(cmap0, base):
    """`work/build/charmap.json` 이 정한 «칸»에 글리프를 찍는다.

    ⛔여기서 칸을 다시 고르지 말 것 — `charmap.slots()` 는 순서를 바꿀 수 있고
      (원문이 쓰는 한자를 뒤로 미룬다), 그러면 두 곳의 배정이 어긋난다.
      **배정은 `tools/charmap.py` 한 곳에서만 정한다.**
    """
    g, meta = bdf.load(BDF)
    data = bytearray(base)
    cmap, miss = {}, []
    for ch, e0 in cmap0.items():
        e = ord(ch)
        if e not in g:
            miss.append(ch); continue
        px = bdf.render(g[e], meta['ascent'], cell=CELL, shift_y=SHIFT_Y)
        rows = [sum(1 << (11 - x) for x in range(12) if px[y][x]) for y in range(12)]
        F.put_full(data, e0['idx'], rows)
        cmap[ch] = e0
    return bytes(data), cmap, miss


def main(argv):
    from iso2048 import Iso
    b = ("F:/hospi/roms/ss roms/Dragon Force II - Kami Sarishi Daichi ni "
         "(Japan) (Rev A)/DF2_JP_2048.iso")
    J = {n: (l, s) for n, l, s in
         json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))}
    base = Iso(b).read(*J['/SATURN.F12'])
    assert len(base) == F.SIZE, len(base)

    import charmap as C
    cmap0 = C.load()                       # ★배정은 `tools/charmap.py` 한 곳에서만 정한다
    out, cmap, miss = build(cmap0, base)
    assert all(cmap[c]['sjis'] == cmap0[c]['sjis'] for c in cmap), '배정 불일치'

    # ── ★반각 필드용: 구 5(가타카나) 칸에도 한글을 넣는다 (`tools/halfwidth.py`)
    #    병종명은 반각 1바이트로 저장되고 «전각 글리프»로 그려지기 때문이다.
    import halfwidth as H
    hm = H.load()
    if hm:
        g, meta = bdf.load(BDF)
        data = bytearray(out)
        for ch, e in hm.items():
            if ord(ch) not in g:
                continue
            px = bdf.render(g[ord(ch)], meta['ascent'], cell=CELL, shift_y=SHIFT_Y)
            rows = [sum(1 << (11 - x) for x in range(12) if px[y][x]) for y in range(12)]
            F.put_full(data, e['idx'], rows)
            # ★★같은 데이터를 «반각 폰트로 그리는 화면»도 있다(징병 화면).
            #   전각 칸만 채우면 그쪽은 원본 가타카나가 그대로 나온다.
            #   12x12 를 **가로 OR 압축**해 8x12 반각 칸에도 넣는다.
            half = []
            for y in range(12):
                v = 0
                for x in range(8):
                    lo, hi = x * 12 // 8, ((x + 1) * 12 + 7) // 8
                    if any((rows[y] >> (11 - k)) & 1 for k in range(lo, min(hi, 12))):
                        v |= 1 << (7 - x)
                half.append(v)
            F.put_half(data, e['code'], half)
        out = bytes(data)
        print('반각 필드용 한글 %d자를 구 5 + 반각 칸에 넣었다' % len(hm))
    os.makedirs(os.path.join(ROOT, 'work', 'build'), exist_ok=True)
    open(os.path.join(ROOT, 'work', 'build', 'SATURN.F12'), 'wb').write(out)
    json.dump(cmap, io.open(os.path.join(ROOT, 'work', 'build', 'charmap.json'), 'w',
                            encoding='utf-8'), ensure_ascii=False, indent=1)
    print('음절 %d개 배정 (한자 칸 %d개 중), 글리프 없는 글자 %d개'
          % (len(cmap), POOL, len(miss)))
    if miss:
        print('   없음:', ''.join(miss[:40]))
    print('-> work/build/SATURN.F12 (%s B) / charmap.json' % format(len(out), ','))


if __name__ == '__main__':
    main(sys.argv[1:])
