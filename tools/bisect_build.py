# -*- coding: utf-8 -*-
"""버그 범위를 좁히는 **시험판**을 만든다 — 한 파일의 «지정 구간»만 원본으로 되돌린다.

  python tools/bisect_build.py <파일> <시작오프셋> <끝오프셋> [--copy]

예) python tools/bisect_build.py NAI_MAIN.BIN 50000 999999 --copy

`--copy` 를 주면 F드라이브 플레이 자리에 바로 올린다.
⚠️시험이 끝나면 `python tools/build_iso.py` 로 정상 한글판을 다시 올릴 것.
"""
import io, json, os, shutil, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdmode1

PLAY = ("F:/hospi/roms/ss roms/Dragon Force II - Kami Sarishi Daichi ni (Japan) (Rev A)/"
        "Dragon Force II - Kami Sarishi Daichi ni (Japan) (Rev A) (Track 1).bin")


def main(argv):
    name, lo, hi = argv[0], int(argv[1]), int(argv[2])
    jp = open(os.path.join(ROOT, 'work', 'jp', name), 'rb').read()
    kr = bytearray(open(os.path.join(ROOT, 'work', 'build', name), 'rb').read())
    hi = min(hi, len(jp))
    n = sum(1 for i in range(lo, hi) if kr[i] != jp[i])
    kr[lo:hi] = jp[lo:hi]
    left = sum(1 for a, b in zip(jp, kr) if a != b)
    print('%s  %d~%d 원복 (%d B 되돌림) / 남은 차이 %d B' % (name, lo, hi, n, left))

    files = {x[0]: (x[1], x[2]) for x in
             json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))}
    lba, size = files['/' + name]
    out = os.path.join(ROOT, 'work', 'TEST (Track 1).bin')
    shutil.copyfile(os.path.join(ROOT, 'work', 'DF2_KR (Track 1).bin'), out)
    f = open(out, 'r+b')
    for i in range(-(-size // 2048)):
        f.seek((lba + i) * 2352)
        sec = bytearray(f.read(2352))
        sec[16:16 + 2048] = bytes(kr[i * 2048:(i + 1) * 2048]).ljust(2048, b'\x00')
        cdmode1.fix(sec)
        f.seek((lba + i) * 2352)
        f.write(sec)
    f.close()
    ok, bad = cdmode1.verify(out, [lba + i for i in range(-(-size // 2048))])
    print('EDC/ECC 정상 %d / 어긋남 %d' % (ok, bad))
    if '--copy' in argv:
        shutil.copyfile(out, PLAY)
        print('F드라이브에 올림')


if __name__ == '__main__':
    main(sys.argv[1:])
