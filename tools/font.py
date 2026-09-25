# -*- coding: utf-8 -*-
"""`/SATURN.F12` 폰트 읽기·쓰기 — DF2 의 폰트는 이 파일 하나가 전부다.

레이아웃 (63,750 B)
    0x0000 ~ 0x077F   반각 8×12 1bpp, 12 B/자 × 160자 (JIS X 0201 코드 0x20~0xBF)
    0x0780 ~ 끝       전각 12×12 1bpp, 18 B/자 × 3,435자

★전각 색인은 JIS X 0208 «구점» 산술 한 줄이다 (색인표 같은 건 없다):
    구 1~5   -> idx = (구-1)*94 + (점-1)            #    0 ~  469
    구 16~47 -> idx = 470 + (구-16)*94 + (점-1)     #  470 ~ 3434
⚠️**구 6·7·8(그리스·키릴·괘선)은 실려 있지 않다.** 그래서 한자 시작이 752 가
   아니라 470 이다 — 여기를 282 만큼 어긋나게 잡으면 한자가 통째로 밀린다.
⚠️**제2수준 한자(구 48 이상)는 없다.**

12×12 는 «12비트씩» 팩한다: 한 줄 12비트 × 12줄 = 144비트 = 18 B, 패딩 없음, MSB first.
"""
import struct

HALF_OFF, HALF_H, HALF_N = 0x000, 12, 160     # 반각
HALF_CODE0 = 0x20                             # 반각 0번 글리프의 JIS X 0201 코드
# ★반각 160칸의 «코드 배열»은 연속이 아니다: `0x20~0x7F`(96칸) + `0xA0~0xDF`(64칸).
#   0x80~0x9F 는 구멍이라 빼야 한다. (칸140 을 렌더하면 `ﾌ`(0xCC) — 96+(0xCC-0xA0)=140 로 검산)
def half_index(code):
    return code - 0x20 if code < 0x80 else 96 + (code - 0xA0)
FULL_OFF, FULL_BPG, FULL_N = 0x780, 18, 3435  # 전각
KANJI_IDX0 = 470                              # 구 16 의 시작 색인
SIZE = FULL_OFF + FULL_N * FULL_BPG           # 63,750


def sjis_to_kuten(ch):
    """문자 -> (구, 점). 전각만."""
    s = ch.encode('cp932')
    if len(s) != 2:
        raise ValueError('전각이 아니다: %r' % ch)
    s1, s2 = s[0], s[1]
    a = s1 - 0x81 if s1 < 0xE0 else s1 - 0xC1
    if s2 < 0x9F:
        ku = a * 2 + 1
        ten = s2 - (0x3F if s2 < 0x7F else 0x40)
    else:
        ku = a * 2 + 2
        ten = s2 - 0x9E
    return ku, ten


def index_of(ch):
    """문자 -> 전각 글리프 색인. 실려 있지 않으면 None."""
    ku, ten = sjis_to_kuten(ch)
    if 1 <= ku <= 5:
        return (ku - 1) * 94 + (ten - 1)
    if 16 <= ku <= 47:
        return KANJI_IDX0 + (ku - 16) * 94 + (ten - 1)
    return None                       # 구 6~8, 구 48 이상(제2수준) = 없음


def full_rows(data, idx):
    """전각 글리프 -> 12개 줄(각 12비트 정수)."""
    o = FULL_OFF + idx * FULL_BPG
    n = int.from_bytes(data[o:o + FULL_BPG], 'big')
    return [(n >> (12 * (11 - y))) & 0xFFF for y in range(12)]


def put_full(data, idx, rows):
    """12개 줄을 전각 글리프 자리에 써 넣는다. `data` 는 bytearray."""
    n = 0
    for r in rows:
        n = (n << 12) | (r & 0xFFF)
    o = FULL_OFF + idx * FULL_BPG
    data[o:o + FULL_BPG] = n.to_bytes(FULL_BPG, 'big')


def half_rows(data, code):
    """반각 글리프 -> 12개 줄(각 8비트)."""
    i = half_index(code)
    o = HALF_OFF + i * HALF_H
    return list(data[o:o + HALF_H])


def put_half(data, code, rows):
    i = half_index(code)
    o = HALF_OFF + i * HALF_H
    data[o:o + HALF_H] = bytes(rows)


def art(rows, w=12):
    return ['' .join('#' if r >> (w - 1 - x) & 1 else '.' for x in range(w)) for r in rows]
