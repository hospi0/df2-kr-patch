# -*- coding: utf-8 -*-
"""내정 메뉴 버튼 10개를 한글로 바꾼 `DF2_NWIN.CHM` 을 만든다 -> `work/build_chm/DF2_NWIN.CHM`

  python tools/build_nwin.py

## `DVE ` 포맷 (영문판이 오라클)
```
멤버 = 헤더 16 B ('DVE ' w h f3 색수 0002 0001)
     + 팔레트 (색수 × 2 B, Saturn RGB555 bit15=1)
     + 스트림: [옵코드 N][리터럴 N 바이트] 반복
```
★**영문판 버튼은 전부 리터럴이다** — `0x20`(=32) + 32 B 를 72줄. 그대로 디코드된다.
⇒ 일본판의 압축 옵코드를 몰라도 **리터럴만으로 유효한 데이터를 만들 수 있다.**
⚠️대신 멤버가 커진다(2,088 -> 2,424 B). 그래서 ISO 재배치가 필요하다.

## 그림
`work/dve2/btn_kr.npy` = 72×64 팔레트 인덱스 10장 (`내정.state` VDP1 `0x16E40`+`0x900`
에서 뜬 원본에 한글을 얹은 것). 만드는 절차는 `docs/` 참조.
"""
import io, json, os, struct, sys

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(ROOT, 'work', 'chm', 'DF2_NWIN.CHM')
OUT = os.path.join(ROOT, 'work', 'build_chm', 'DF2_NWIN.CHM')
BTN = list(range(8, 18))                 # 버튼 멤버 번호


def members(d):
    cnt = struct.unpack('>I', d[:4])[0] // 4
    offs = [struct.unpack('>I', d[i * 4:i * 4 + 4])[0] for i in range(cnt)]
    uniq = sorted(set(offs))
    end = {o: e for o, e in zip(uniq, uniq[1:] + [len(d)])}
    return offs, end


def encode(pix):
    """72×64 인덱스 -> 리터럴 스트림 (한 줄 = 옵코드 0x20 + 32 B)"""
    out = bytearray()
    h, w = pix.shape
    for y in range(h):
        row = bytearray()
        for x in range(0, w, 2):
            row.append((int(pix[y, x]) << 4) | int(pix[y, x + 1]))
        out.append(len(row))
        out += row
    return bytes(out)


def main():
    d = open(SRC, 'rb').read()
    offs, end = members(d)
    kr = np.load(os.path.join(ROOT, 'work', 'dve2', 'btn_kr.npy'))
    body = {}
    for i, o in enumerate(offs):
        body[i] = d[o:end[o]]
    for k, i in enumerate(BTN):
        old = body[i]
        hdr = old[:16]
        w, h, f3, col = struct.unpack('>4H', hdr[4:12])
        pal = old[16:16 + col * 2]
        new = hdr + pal + encode(kr[k])
        print('#%-3d %dx%d 색%d   %5d -> %5d B  (%+d)' % (i, w, h, col, len(old), len(new), len(new) - len(old)))
        body[i] = new

    # ── 새 오프셋표: 원래 «데이터 순서»를 지키고, 별칭(#32=#0)도 유지
    order = sorted(range(len(offs)), key=lambda i: (offs[i], i))
    seen, pos, newoff = {}, len(offs) * 4, {}
    out = bytearray()
    for i in order:
        if offs[i] in seen:
            newoff[i] = seen[offs[i]]; continue
        seen[offs[i]] = pos
        newoff[i] = pos
        out += body[i]
        pos += len(body[i])
    head = b''.join(struct.pack('>I', newoff[i]) for i in range(len(offs)))
    blob = head + bytes(out)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'wb').write(blob)
    print('\n%s  %d -> %d B (%+d) / %d섹터 -> %d섹터'
          % (os.path.basename(OUT), len(d), len(blob), len(blob) - len(d),
             -(-len(d) // 2048), -(-len(blob) // 2048)))


if __name__ == '__main__':
    main()
