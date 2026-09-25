# -*- coding: utf-8 -*-
"""RetroArch(Beetle Saturn) 세이브스테이트에서 RAM·VRAM·CRAM 을 잘라낸다.

★`MAIN` 섹션의 변수는 **`[이름길이 u8][이름][크기 u32 LE][데이터]`** 다.
  이름 «다음»이 데이터다 — 예전에 9바이트 앞에서 자르는 바람에 타일 정렬이
  전부 깨져 「렌더해 보니 잡음」이라는 오판을 했다.

★VDP1 VRAM 과 Work RAM 은 **swap16** 이다. BackupRAM 은 아니다
  (검산: BackupRAM 머리가 평문 `BackupRam Format`).
"""
import os, sys, struct

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rzip

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'work', 'mem')

# 이름 -> (스왑해야 하는가, 기대 크기)  ※같은 이름 `VRAM` 이 VDP1·VDP2 둘 다 있어
#   «등장 순서»로 가른다: 먼저 나오는 VRAM 이 VDP1.
WANT = [('VRAM', 'VDP1_VRAM', True), ('VRAM', 'VDP2_VRAM', False),
        ('CRAM', 'CRAM', False), ('WorkRAML', 'WorkRAML', True),
        ('WorkRAMH', 'WorkRAMH', True), ('BackupRAM', 'BackupRAM', False)]


def swap16(d):
    if len(d) & 1:
        d += b'\x00'
    b = bytearray(d)
    b[0::2], b[1::2] = d[1::2], d[0::2]
    return bytes(b)


def find_vars(d):
    """[이름길이][이름][크기 u32 LE] 를 만족하는 자리를 훑는다."""
    hits = []
    for i in range(1, len(d) - 40):
        n = d[i - 1]
        if not (3 <= n <= 24):
            continue
        nm = d[i:i + n]
        if not all(48 <= c <= 122 and (c < 58 or c > 64) or c == 95 for c in nm):
            continue
        try:
            name = nm.decode('ascii')
        except Exception:
            continue
        sz = struct.unpack_from('<I', d, i + n)[0]
        if 4096 <= sz <= 8 << 20 and i + n + 4 + sz <= len(d):
            hits.append((i, name, i + n + 4, sz))
    return hits


def main(state):
    snap = rzip.unpack(state)[0]      # (바이트, 청크, 총크기)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(ROOT, 'work', 'df2.state.bin'), 'wb').write(snap)
    hits = find_vars(snap)
    used = set()
    for want, tag, sw in WANT:
        for k, (i, name, off, sz) in enumerate(hits):
            if name != want or k in used:
                continue
            used.add(k)
            blob = snap[off:off + sz]
            open(os.path.join(OUT, tag + '.bin'), 'wb').write(blob)
            open(os.path.join(OUT, tag + '_swap.bin'), 'wb').write(swap16(blob))
            print('%-10s off=0x%06X  %10s B  %s'
                  % (tag, off, format(sz, ','), 'swap16 사용' if sw else '스왑 안 함'))
            break
        else:
            print('X %s 를 못 찾았다' % tag)


if __name__ == '__main__':
    main(sys.argv[1])
