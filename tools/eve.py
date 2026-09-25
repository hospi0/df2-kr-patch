# -*- coding: utf-8 -*-
"""`.EVE` 텍스트 코덱 — ★1바이트 사용자표를 규명했다 (2026-08-22).

표는 **실행 파일 안에 있다**: `/NAI_MAIN.BIN`
  · `0x000C2C` — 표 A, 64칸, 코드 **0x40~0x7F**
  · `0x000CEC` — 표 B, 64칸, 코드 **0xA0~0xDF**
각 칸은 **Shift-JIS 2바이트(BE 배열)** 다. 즉 1바이트 코드 → 전각 글자 한 자.
같은 표가 `/SPE_MAIN.BIN`(0x000C60 / 0x000D20)·`/TA_MAIN.BIN`(0x01E05C / 0x01E11C)
에도 사본으로 있다. ⚠️**바꿀 때는 세 파일을 다 고쳐야 한다.**

## 코드 체계
| 범위 | 뜻 |
|---|---|
| `0x00~0x3F` | 제어코드 (표에 없다) |
| `0x40~0x7F` | 표 A — 빈도순. `！？女…‥でをがぎだげごゃゅょっ見` + あ~ぱ |
| `0x80`, `0xF0~0xFF` | 미사용/제어 |
| `0x81~0x9F`, `0xE0~0xEF` | **Shift-JIS 선두 바이트** (한자·기타 2바이트 글자) |
| `0xA0~0xDF` | 표 B — JIS X 0201 반각 배열이지만 **전각 글자로** 찍는다. 단 `0xA6~0xAB` 여섯 칸은 `ｦｧｨｩｪｫ` 대신 **`ダバビブベボ`** 로 바뀌어 있다 |

⛔「1바이트 = 히라가나」 가정의 통계적 치환 해독은 **실패했다**(표 A 에 `女`·`見` 이 있다).
   해답은 «코드가 쓰는 표를 찾는 것»이었다 → [[feedback_font_base_from_descriptor_not_statistics]]

문자열 틀: `85` = 시작 / `15` = 끝.
"""
import os

TABLE_FILE = '/NAI_MAIN.BIN'
OFF_A, OFF_B, N = 0x000C2C, 0x000CEC, 64
COPIES = {'/NAI_MAIN.BIN': (0x000C2C, 0x000CEC),
          '/SPE_MAIN.BIN': (0x000C60, 0x000D20),
          '/TA_MAIN.BIN':  (0x01E05C, 0x01E11C)}
STR_BEG = (0x85, 0xBE)      # ★시작 마커도 둘이다 — `85`(11,228개) + `BE`(384개)
STR_END = (0x15, 0x00)      # ★종단자는 둘이다 — 대부분 0x15, 선택지 계열은 0x00


def load_tables(data):
    """`NAI_MAIN.BIN` 바이트 -> (표A, 표B) 각 64자 리스트"""
    def grab(off):
        out = []
        for i in range(N):
            try:
                c = data[off + i * 2:off + i * 2 + 2].decode('cp932')
            except Exception:
                c = '�'
            out.append(c if len(c) == 1 else '�')
        return out
    return grab(OFF_A), grab(OFF_B)


def decode(raw, ta, tb, ctrl='<%02X>'):
    """`.EVE` 문자열 바이트 -> 글자. 제어코드는 `<XX>` 로 남긴다."""
    out = []
    i = 0
    n = len(raw)
    while i < n:
        b = raw[i]
        if 0x40 <= b <= 0x7F:
            out.append(ta[b - 0x40]); i += 1
        elif 0xA0 <= b <= 0xDF:
            out.append(tb[b - 0xA0]); i += 1
        elif (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF) and i + 1 < n:
            try:
                out.append(raw[i:i + 2].decode('cp932'))
            except Exception:
                out.append('�')
            i += 2
        else:
            out.append(ctrl % b); i += 1
    return ''.join(out)


def encode(text, ta, tb):
    """글자 -> `.EVE` 바이트. 표에 있으면 1바이트, 없으면 Shift-JIS 2바이트."""
    ra = {c: 0x40 + i for i, c in enumerate(ta) if c != '�'}
    rb = {c: 0xA0 + i for i, c in enumerate(tb) if c != '�'}
    out = bytearray()
    for ch in text:
        if ch in ra:
            out.append(ra[ch])
        elif ch in rb:
            out.append(rb[ch])
        else:
            out += ch.encode('cp932')
    return bytes(out)


def strings(data, ta=None, tb=None, lead=0xA0):
    """`85` 로 시작하는 문자열 자리 목록 -> [(시작, 끝)] (본문 구간)

    ★종단자는 **`0x15` 또는 `0x00`** 이다. `0x15` 만 보면 선택지 계열 80개가
      종단을 못 찾고 **뒤쪽 바이트코드를 통째로 물고 들어온다**.
    ★`0x85` 는 **Shift-JIS 선두 바이트이기도 하다** — 그래서 시작 판정을 그냥
      `0x85` 로 하면 문자열 «한가운데»에서 잘못 끊긴다.
      진짜 문자열은 거의 다 `85 A0`(전각 공백)으로 시작한다. 나머지는
      **깨끗하게 디코드되고 일본어 글자가 들어 있는지**로 가린다.
    ★**영문판은 `85 20`**(반각 공백)으로 시작한다 → `lead=0x20` 으로 부를 것.
    ★★**시작 마커는 `0x85` 하나가 아니다 — `0xBE` 도 있다**(384개, `SPEECH*` 에 몰려 있다).
      `0xBE` 는 표 B 의 `セ` 이기도 해서 «본문 글자»로 오독되기 쉽다. 가려내는 법 =
      **마커 «앞» 바이트가 제어바이트(<0x20)** 여야 한다. 이 조건으로 세면 정확히
      `85` 11,228 + `BE` 384 = **11,612개**가 나온다.
    """
    out = []
    i = 0
    n = len(data)
    while i < n:
        if data[i] in STR_BEG:
            j = i + 1
            while j < n and data[j] not in STR_END:
                j += 1
            if j < n and j > i + 1:
                ok = data[i + 1] == lead
                if not ok and ta is not None and lead == 0xA0:
                    t = decode(data[i + 1:j], ta, tb)
                    ok = ('�' not in t
                          and any('぀' <= c <= 'ヿ' or '一' <= c <= '鿿'
                                  for c in t))
                if ok:
                    out.append((i + 1, j))
                    i = j + 1
                    continue
        i += 1
    return out
