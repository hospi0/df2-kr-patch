# -*- coding: utf-8 -*-
"""★시험 빌드 = 직전 배포 디스크에 «이번에 바뀐 바이트만» 제자리로 얹기 (2026-12-22)

  python tools/overlay_build.py <바탕 트랙1.bin> <옛 빌드 폴더> <새 빌드 폴더> <출력 트랙1.bin>

옛 빌드(work/build) ↔ 새 빌드를 파일별로 비교해 «바뀐 바이트 구간»만 바탕 디스크의 그 파일 자리에 쓴다.
  · 그래픽 빌더·relocate_iso 가 따로 넣은 내용(바탕 디스크에만 있는 것)을 덮지 않는다.
  · 바꿀 구간의 바탕 바이트가 «옛 빌드와 같은지» 확인한다(다르면 멈춤 — 바탕이 예상과 다름).
  · 파일 크기는 같아야 한다(디렉터리 안 건드림). 바뀐 섹터만 EDC/ECC 재계산.
"""
import os, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import iso9660, cdmode1
SEC, OFF, LEN = 2352, 16, 2048


def main(base, oldd, newd, out):
    iso = iso9660.Iso(base)
    files = {p.upper(): (lba, size) for p, lba, size in iso.walk()}
    iso.f.close()
    shutil.copyfile(base, out)
    fo = open(out, 'r+b')
    nsec = nbyte = 0
    for fn in sorted(os.listdir(newd)):
        if '/' + fn.upper() not in files:
            continue                      # 검산용 부산물(eve_pages.json 등)은 디스크 파일이 아니다
        new = open(os.path.join(newd, fn), 'rb').read()
        op = os.path.join(oldd, fn)
        if os.path.exists(op):
            old = open(op, 'rb').read()
        else:                             # 옛 빌드에 없는 파일(그림 빌더 산출물) = 바탕 디스크 그대로가 기준
            ib = iso9660.Iso(base); old = ib.read(*files['/' + fn.upper()]); ib.f.close()
        if old == new: continue
        assert len(old) == len(new), ('크기 다름', fn)
        lba, size = files['/' + fn.upper()]
        assert size == len(new), ('디스크 크기 다름', fn, size, len(new))
        dirty = sorted({i // LEN for i in range(len(new)) if old[i] != new[i]})
        for s in dirty:
            fo.seek((lba + s) * SEC); sec = bytearray(fo.read(SEC))
            a, b = s * LEN, min((s + 1) * LEN, len(new))
            cur = sec[OFF:OFF + (b - a)]
            for i in range(b - a):
                if old[a + i] != new[a + i]:
                    assert cur[i] == old[a + i], ('⛔바탕 디스크가 옛 빌드와 다름', fn, a + i)
                    cur[i] = new[a + i]; nbyte += 1
            sec[OFF:OFF + (b - a)] = cur
            cdmode1.fix(sec)
            fo.seek((lba + s) * SEC); fo.write(sec); nsec += 1
        print('%-14s LBA %6d  섹터 %3d' % (fn, lba, len(dirty)))
    fo.close()
    print('바뀐 섹터 %d · 바이트 %d -> %s' % (nsec, nbyte, out))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(*sys.argv[1:5])
