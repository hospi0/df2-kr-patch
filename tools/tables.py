# -*- coding: utf-8 -*-
"""이름·설명 테이블(`*.BIN`) — **고정 폭 레코드**. 구조 확정 (2026-08-22).

찾은 방법: **JP↔EN 차분 마스크의 «열 평균»**. 크기가 같은 두 판을 겹쳐 레코드 간격 `s`로
접으면, 텍스트 자리는 열마다 «거의 항상 다름»(1.0)이고 수치 자리는 «거의 항상 같음»(0.0)이다.
간격은 그 대비가 가장 뚜렷해지는 값으로 잡는다.
⚠️자기상관은 **배수**(2배·3배·6배)를 고르기 쉽다 — 파일 크기가 «딱 나누어떨어지는»
  최소값으로 되짚을 것.

| 파일 | 간격 | 레코드 | 텍스트 필드 (오프셋+최대바이트) |
|---|---|---|---|
| `HEISYU.BIN` | 16 | 42 | 이름 `0x00`+16 |
| `MAGIC.BIN` | 38 | 61 | 이름 `0x00`+16 · 대상 `0x14`+6 |
| `CASTLE.BIN` | 48 | 95 | 이름 `0x00`+18 |
| `DF.BIN` | 124 | 200 | 이름 `0x00`+16 |
| `ITEM.BIN` | 146 | 121 | 이름 `0x00`+16 · 분류 `0x18`+18 · 설명1 `0x32`+38 · 설명2 `0x58`+38 |
| `JOB.BIN` | 18 | 170 | 이름 `0x00`+18 — ⚠️**머리 192 B 를 건너뛴다**(꼬리 12 B 도 남는다) |

## ★안전 예산 (실측, 종단자 몫까지 반영)
| 파일 | 필드 | 필드폭 | 원문최대 | **안전예산** |
|---|---|---|---|---|
| `HEISYU.BIN` | name | 16 | 14 | **15** |
| `MAGIC.BIN` | name | 16 | 16 | **16** (꽉 채운 원문 27개, 뒤가 늘 0) |
| `MAGIC.BIN` | target | 6 | 6 | **6** (꽉 채운 원문 54개) |
| `CASTLE.BIN` | name | 18 | 14 | **18** |
| `DF.BIN` | name | 16 | 12 | **15** |
| `ITEM.BIN` | name | 16 | 14 | **16** |
| `ITEM.BIN` | kind | 18 | 18 | **18** |
| `ITEM.BIN` | desc1 | 38 | 34 | **37** |
| `ITEM.BIN` | desc2 | 38 | 34 | **38** |
| `JOB.BIN` | name | 18 | 16 | **17** |

## ★★2026-08-27 — 「원문이 짧으니 뒤는 다 빈칸」은 틀렸다 (실기 버그)
`ITEM.BIN` 은 레코드 **끝 20 B(`0x7E`~`0x91`) = u16 BE 10개짜리 수치 블록**이다.
`0x82` Str·`0x84` Def 보정, **`0x90` = 장착 가능 직업 비트마스크**(글라디에이터 `0x0022`
= 전사·검사만, 방패 `0x8C02`, 반지·두루마리 `0xFFFE` = 전 직업).
분류 뒤 `0x2A`~`0x31` 8 B 도 마찬가지로 «남는 자리»가 아니다.
desc2 를 58 로 잡아 **NUL 패딩이 이 블록을 통째로 지우자 장비를 아무에게도 못 넘기고**
능력치 보정도 사라졌다(120레코드 전부). ⇒ 필드 폭은 «원문 최대」가 아니라
**영문패치가 한 번도 안 건드린 열**로 확정할 것 → [[feedback_never_blind_byte_replace_source]]

판정 기준 = **필드 «바로 다음» 바이트가 모든 레코드에서 0 이면** 필드를 꽉 채워도 된다
(그 0 이 종단자 노릇을 한다). 아니면 한 칸을 종단자로 남긴다.
⚠️`MAGIC.target` 은 **6 B = 한글 3자**뿐이다(원문 `敵武将`·`敵全員`). 아주 빠듯하다.

★필드는 **NUL 종단 + NUL 패딩**이다. 번역은 «필드 최대바이트 − 1»(종단자 몫) 안에 넣는다
  → [[feedback_name_field_not_string_length]] (예산은 원문 길이가 아니라 «고정 필드»다)
★`BT_MSG.BIN`·`BT_MSGW.BIN` 은 **고정 격자가 아니다** — `scan_msg()` 를 쓸 것.
머리 `0x800` 까지는 전부 0. 그 뒤 메시지는 **32 B 경계**에 놓이고 대개 **96 B 간격**이지만
섹션이 바뀌면 간격이 800·2848 처럼 **96의 배수가 아닌 값**으로 튀어 «격자 위상»이 바뀐다.
그래서 고정 stride 로 읽으면 2,514개 중 925개만 잡힌다.
**개행은 `0x0A`** 다(`.EVE` 는 `0x0D`).
"""
import io, json, os

LAYOUT = {
    '/HEISYU.BIN': (16, 0, [('name', 0x00, 16)]),
    '/MAGIC.BIN':  (38, 0, [('name', 0x00, 16), ('target', 0x14, 6)]),
    '/CASTLE.BIN': (48, 0, [('name', 0x00, 18)]),
    '/DF.BIN':     (124, 0, [('name', 0x00, 16)]),
    # ⛔`kind` 26·`desc2` 58 은 **오판이었다** — 그 뒤가 수치 자리다 (아래 ★주석)
    '/ITEM.BIN':   (146, 0, [('name', 0x00, 16), ('kind', 0x18, 18),
                             ('desc1', 0x32, 38), ('desc2', 0x58, 38)]),
}


# 필드를 꽉 채워도 되는가 — 필드 «다음» 바이트가 모든 레코드에서 0 인 곳만 허용
SAFE = {
    ('/HEISYU.BIN', 'name'): 15, ('/MAGIC.BIN', 'name'): 16, ('/MAGIC.BIN', 'target'): 6,
    # ★★`/ITEM.BIN name` = **15** — 16(폭)까지 꽉 채우면 실기가 «멈춘다».
    #   2026-09-02 제보: 「마술사의두루마리」·「매인간의두루마리」(16 B) 사용 시 정지,
    #   「기병의두루마리」(14 B) 는 정상. 원본 일본판 최대 14 B / 영문판 15 B 로
    #   **아무도 폭을 꽉 채우지 않았다** = 종단자 자리가 필요한 필드다.
    #   ⚠️한글은 2 B 단위라 실질 상한은 **14 B(7자)**.
    ('/CASTLE.BIN', 'name'): 18, ('/DF.BIN', 'name'): 15, ('/ITEM.BIN', 'name'): 15,
    ('/ITEM.BIN', 'kind'): 18, ('/ITEM.BIN', 'desc1'): 37, ('/ITEM.BIN', 'desc2'): 38,
    ('/JOB.BIN', 'name'): 17,
}


def cut(raw):
    i = raw.find(b'\x00')
    return raw if i < 0 else raw[:i]


MSG_FILES = ('/BT_MSG.BIN', '/BT_MSGW.BIN')
# ★`JOB.BIN` 은 **고정 격자가 아니다** — 대개 18 B 간격이지만 중간에 6 B 씩 어긋나는
#   자리가 있어 고정 stride 로 읽으면 `ャー`·`ター` 같은 조각이 나온다. 순차 훑기로 읽는다.
JOB_FILE, JOB_HEAD = '/JOB.BIN', 0xC0
MSG_HEAD, MSG_ALIGN = 0x800, 32
NUL = bytes(1)          # ⚠️소스에 생 NUL 을 넣지 말 것 → [[feedback_never_blind_byte_replace_source]]


def scan_msg(data, head=MSG_HEAD, align=MSG_ALIGN):
    """`BT_MSG*` 전용 — 32 B 경계에서 NUL 종단 문자열을 «순차»로 훑는다.
    예산은 «다음 메시지 시작까지»다(고정 필드가 아니다)."""
    out = []
    o, n = head, len(data)
    while o + align <= n:
        if data[o] == 0:
            o += align; continue
        z = data.find(NUL, o)
        out.append((o, z - o))
        o = ((z - head) // align + 1) * align + head
    return out


def scan_job(data, head=JOB_HEAD):
    """`JOB.BIN` 전용 순차 훑기 -> [(오프셋, 길이)]. 2 B 경계, NUL 종단, 4 B 이상만."""
    out = []
    o, n = head, len(data)
    while o < n - 1:
        if data[o] == 0:
            o += 2; continue
        z = data.find(NUL, o)
        if z < 0:
            break
        a = o
        if z - a >= 2 and data[a] < 0x80:      # 앞에 붙은 1바이트 찌꺼기(`2マジシャン`) 떼기
            a += 1
        if z - a >= 4:
            try:
                data[a:z].decode('cp932')
                out.append((a, z - a))
            except Exception:
                pass
        o = z + 1
        while o < n and data[o] == 0:
            o += 1
    return out


def read_job(name, data, en=None):
    sp = scan_job(data)
    out = []
    for i, (o, l) in enumerate(sp):
        room = (sp[i + 1][0] - o) if i + 1 < len(sp) else 18
        e = ''
        if en is not None and o < len(en):
            z = en.find(NUL, o)
            e = en[o:z].decode('cp932', 'replace')
        out.append({'file': name, 'rec': i, 'field': 'name', 'off': o,
                    'max': room - 1, 'ja': data[o:o + l].decode('cp932', 'replace'), 'en': e})
    return out


def read_msg(name, data, en=None):
    """[(오프셋, 길이, 예산, 원문, 영문)] — 영문은 «같은 오프셋»에서 읽는다."""
    sp = scan_msg(data)
    out = []
    for i, (o, l) in enumerate(sp):
        room = (sp[i + 1][0] - o) if i + 1 < len(sp) else len(data) - o
        e = ''
        if en is not None and o < len(en):
            z = en.find(NUL, o)
            e = en[o:z].decode('cp932', 'replace')
        out.append({'file': name, 'rec': i, 'field': 'msg', 'off': o,
                    'max': room - 1, 'ja': data[o:o + l].decode('cp932', 'replace'), 'en': e})
    return out


def read(name, data):
    """(레코드번호, 필드이름, 오프셋, 최대바이트, 원문) 목록"""
    stride, head, fields = LAYOUT[name]
    n = (len(data) - head) // stride
    out = []
    for r in range(n):
        base = head + r * stride
        for fn, fo, fl in fields:
            raw = cut(data[base + fo:base + fo + fl])
            if not raw:
                continue
            out.append({'file': name, 'rec': r, 'field': fn,
                        'off': base + fo, 'max': fl,
                        'ja': raw.decode('cp932', 'replace')})
    return out


def write(name, data, values):
    """`values` = {(레코드, 필드): 바이트}. 제자리 덮어쓰고 NUL 패딩."""
    stride, head, fields = LAYOUT[name]
    out = bytearray(data)
    over = []
    for (r, fn), enc in values.items():
        fo, fl = next((o, l) for f, o, l in fields if f == fn)
        base = head + r * stride + fo
        if len(enc) > SAFE.get((name, fn), fl - 1):
            over.append((name, r, fn, len(enc), SAFE.get((name, fn), fl - 1))); continue
        out[base:base + fl] = enc + bytes(fl - len(enc))
    return bytes(out), over
