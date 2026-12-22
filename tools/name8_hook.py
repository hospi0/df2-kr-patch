# -*- coding: utf-8 -*-
"""★작은 8×8 이름표 한글 훅 (2026-12-22, 하스피 «반각 ㄱ»)

전각→반각 변환 함수(사단 편성 아래 이름표·병종 등)가 글자마다 부르는 8×8 그리기 함수
(0.BIN 0x060127F4: 글꼴 = 램 0x0601284A + 코드×8 → VDP1)의 리터럴을 훅으로 돌린다.
훅: 지금 글자(글자 포인터−2)가 «한자 칸 한글»(SJIS 선두 0x88~0x98)이면
    8×8 그림 표에서 찾아 글꼴 «임시 칸»(코드 0x7F)에 복사하고 R5=0x7F 로 원래 그리기 함수에 넘긴다.
    표에 없으면 R5=0x20(빈칸, B안). 그 밖(가나 칸 0x83·기호 0x81)은 원래 결과 그대로.
그림 표 = SATURN.F12 의 2구 칸(0x819F~0x81F4, 86칸, 파일 0xE1C~, LWRAM 0x00200E1C).
  원본은 이 칸들에 «반각 가타카나 그림»을 두고 목록 그리기가 가타카나를 여기로 돌렸는데,
  그 판정 상수를 0 으로 바꿨으므로(insert.py «목록 가나 전각화») 이제 안 쓰는 칸이다. 0x81F5(ー)는 그대로.
"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm

BLIT = 0x060127F4
FONT8 = 0x0601284A
SCR_CODE = 0x7F
F12_OFF, F12_LEN, LWRAM = 0xE1C, 86 * 18, 0x00200000
# (파일, 그리기 함수 리터럴 자리 파일 오프셋, 글자 포인터 레지스터)
SITES = [('/TA_MAIN.BIN', 0xEAA8, 'r12'), ('/TA_MAIN.BIN', 0x20CD8, 'r8'),
         ('/NAI_MAIN.BIN', 0x6C44, 'r9'), ('/SPE_MAIN.BIN', 0x3E74, 'r9')]


def table(chars, cmap):
    """-> (F12 2구 칸에 쓸 바이트, 글자 수). 앞: 코드 u16 목록, 뒤: 8×8 그림"""
    import font8, bdf
    g, meta = bdf.load(font8.BDF7)
    keys, gl = [], []
    for ch in sorted(chars, key=lambda c: int(cmap[c]['sjis'], 16)):
        r = font8.render(ch, g, meta)
        if r is None:
            continue
        keys.append(int(cmap[ch]['sjis'], 16)); gl.append(r)
    blob = b''.join(struct.pack('>H', k) for k in keys) + b''.join(gl)
    assert len(blob) <= F12_LEN, ('2구 칸 넘침', len(blob))
    return blob + bytes(F12_LEN - len(blob)), len(keys)


def asm(preg, n):
    lst = LWRAM + F12_OFF
    gly = lst + 2 * n
    scr = FONT8 + SCR_CODE * 8
    return f"""
h:
    mov    {preg},r0
    add    #-2,r0
    mov.b  @r0+,r1
    extu.b r1,r1
    mov    r1,r2
    add    #-128,r2
    add    #-8,r2
    mov    #17,r3
    cmp/hs r3,r2
    bt     go
    mov.b  @r0,r2
    extu.b r2,r2
    shll8  r1
    or     r2,r1
    mov.l  #{lst},r7
    mov.l  #{n},r3
    mov    #0,r2
lp:
    mov.w  @r7+,r0
    extu.w r0,r0
    cmp/eq r0,r1
    bt     found
    add    #1,r2
    cmp/eq r3,r2
    bf     lp
    bra    go
    mov    #32,r5
found:
    shll2  r2
    shll   r2
    mov.l  #{gly},r0
    add    r2,r0
    mov.l  #{scr},r1
    mov    #8,r3
cp:
    mov.b  @r0+,r2
    mov.b  r2,@r1
    add    #1,r1
    dt     r3
    bf     cp
    mov    #127,r5
go:
    mov.l  #{BLIT},r0
    jmp    @r0
    nop
    .pool
"""
