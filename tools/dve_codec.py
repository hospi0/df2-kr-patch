# -*- coding: utf-8 -*-
"""★DVE 압축 풀기·압축 (2026-12-22, 0.BIN 0x06013194 + 줄 명령 0x0601327C 디스어셈블로 확정)

머리: 'DVE ' w h f3 ncol u16 x? xor  (+4 w · +6 h · +8 f3(>0 이면 워드=2화소 단위, 0 이면 바이트) · +10 색 수 · +14 xor)
그 뒤 팔레트 ncol×u16, 그 뒤 스트림.
줄마다(높이 h 번):
  ① 줄 명령(buf = 코드 w/2 개, 함수 처음에 0 으로 비움 · 줄 사이 유지):
     op 바이트: n=(op&0x3F)+1, 종류=op>>6
       xor=0: 0 채움0 · 1 한 바이트 n번 채움 · 2 증가(v,v+1..) · 3 리터럴 n
       xor>0: 0 건너뜀(윗줄 그대로) · 1 buf^=한 바이트 · 2 buf^=증가 · 3 buf^=리터럴
  ② 코드마다: 0 이면 스트림에서 새 값(워드 모드 2B BE / 바이트 모드 1B)을 읽어 사전[R13]에 넣음
     (R13 = 직전 R12, R12 는 1..255 순환, 시작 1). 0 아니면 사전[코드].  사전은 줄 사이 유지.
"""
import struct


def header(m):
    w, h, f3, ncol, _x, xr = struct.unpack_from('>6H', m, 4)
    return w, h, f3, ncol, xr


def decode(m):
    w, h, f3, ncol, xr = header(m)
    pal = [struct.unpack_from('>H', m, 16 + i * 2)[0] for i in range(ncol)]
    p = 16 + ncol * 2
    n = w // 2
    buf = [0] * 256
    dic = [0] * 256
    r12 = 1
    rows = []
    for y in range(h):
        i = 0
        while i < n:
            op = m[p]; p += 1
            k = (op & 0x3F) + 1; t = op >> 6
            if xr:
                if t == 0:
                    pass
                elif t == 1:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] ^= v
                elif t == 2:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] ^= (v + j) & 0xFF
                else:
                    for j in range(k): buf[i + j] ^= m[p + j]
                    p += k
            else:
                if t == 0:
                    for j in range(k): buf[i + j] = 0
                elif t == 1:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] = v
                elif t == 2:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] = (v + j) & 0xFF
                else:
                    for j in range(k): buf[i + j] = m[p + j]
                    p += k
            i += k
        row = []
        for j in range(n):
            c = buf[j]
            if c:
                v = dic[c]
            else:
                if f3 > 0:
                    v = (m[p] << 8) | m[p + 1]; p += 2
                else:
                    v = m[p]; p += 1
                dic[r12] = v
                r12 = (r12 + 1) & 0xFF or 1
            row.append(v)
        px = []
        for v in row:
            if f3 > 0: px += [v >> 8, v & 0xFF]
            else: px += [v >> 4, v & 15]
        rows.append(px)
    return dict(w=w, h=h, pal=pal, rows=rows, end=p, state=None)


def decode_state(m, upto):
    """+ valid(쓴 사전 칸) 도 돌려준다 → (p, buf, dic, r12, valid)"""
    return _decode_state(m, upto)


def _decode_state(m, upto):
    """upto 줄까지 풀고 (스트림 위치, buf, dic, r12) 반환 — 중간부터 다시 압축할 때"""
    w, h, f3, ncol, xr = header(m)
    p = 16 + ncol * 2; n = w // 2
    buf = [0] * 256; dic = [0] * 256; r12 = 1; valid = set()
    for y in range(upto):
        i = 0
        while i < n:
            op = m[p]; p += 1
            k = (op & 0x3F) + 1; t = op >> 6
            if xr:
                if t == 1:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] ^= v
                elif t == 2:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] ^= (v + j) & 0xFF
                elif t:
                    for j in range(k): buf[i + j] ^= m[p + j]
                    p += k
            else:
                if t == 0:
                    for j in range(k): buf[i + j] = 0
                elif t == 1:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] = v
                elif t == 2:
                    v = m[p]; p += 1
                    for j in range(k): buf[i + j] = (v + j) & 0xFF
                else:
                    for j in range(k): buf[i + j] = m[p + j]
                    p += k
            i += k
        for j in range(n):
            if not buf[j]:
                v = (m[p] << 8) | m[p + 1] if f3 > 0 else m[p]
                p += 2 if f3 > 0 else 1
                dic[r12] = v; valid.add(r12); r12 = (r12 + 1) & 0xFF or 1
    return p, buf, dic, r12, valid


def encode_rows(rows, w, f3, xr, buf, dic, r12, valid=None):
    """rows(화소) → 스트림 바이트. buf/dic/r12 = 시작 상태(복사해서 씀). 사전 쓰임은 «지금 사전에 있는 값»만 참조."""
    assert xr and f3 > 0, '지금은 xor·워드 모드만'
    buf = list(buf); dic = list(dic); n = w // 2
    # ★게임은 사전 표를 비우지 않는다 → «쓴 적 있는 칸»만 참조(valid)
    valid = set(valid) if valid is not None else {i for i in range(1, 256) if dic[i] is not None and False}
    out = bytearray()
    for px in rows:
        words = [(px[2 * j] << 8) | px[2 * j + 1] for j in range(n)]
        # 코드 정하기: 사전에 있으면 그 번호(윗줄 코드와 같으면 우선), 없으면 0(새 값)
        codes, raw = [], []
        d2 = list(dic); r = r12; v2 = set(valid)
        for j, v in enumerate(words):
            pc = buf[j]
            if pc and pc in v2 and d2[pc] == v:
                c = pc
            else:
                c = next((i for i in v2 if d2[i] == v), 0)
            if c == 0:
                raw.append(v); d2[r] = v; v2.add(r); r = (r + 1) & 0xFF or 1
            codes.append(c)
        out += row_ops([codes[j] ^ buf[j] for j in range(n)])
        for v in raw:
            out += struct.pack('>H', v)
        buf[:n] = codes; dic = d2; r12 = r; valid = v2
    return bytes(out)


def row_ops(x):
    """xor 값 줄 x → 가장 짧은 명령열(최소 비용 동적 계획). 0 건너뜀(1B) · 1 같은 값(2B) · 2 증가(2B) · 3 리터럴(1+k B), 한 명령 최대 64"""
    n = len(x); INF = 1 << 30
    best = [INF] * (n + 1); best[n] = 0; how = [None] * (n + 1)
    for i in range(n - 1, -1, -1):
        # 건너뜀
        k = 0
        while i + k < n and k < 64 and x[i + k] == 0:
            k += 1
            c = 1 + best[i + k]
            if c < best[i]: best[i], how[i] = c, (0, k)
        # 같은 값
        k = 0
        while i + k < n and k < 64 and x[i + k] == x[i]:
            k += 1
            c = 2 + best[i + k]
            if c < best[i]: best[i], how[i] = c, (1, k)
        # 증가
        k = 0
        while i + k < n and k < 64 and x[i + k] == (x[i] + k) & 0xFF:
            k += 1
            c = 2 + best[i + k]
            if c < best[i]: best[i], how[i] = c, (2, k)
        # 리터럴
        for k in range(1, min(64, n - i) + 1):
            c = 1 + k + best[i + k]
            if c < best[i]: best[i], how[i] = c, (3, k)
    out = bytearray(); i = 0
    while i < n:
        t, k = how[i]
        out.append((t << 6) | (k - 1))
        if t in (1, 2): out.append(x[i])
        elif t == 3: out += bytes(x[i:i + k])
        i += k
    return bytes(out)
