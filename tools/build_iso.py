# -*- coding: utf-8 -*-
"""바뀐 파일을 Track 1 에 **제자리로** 써서 한글판 이미지를 만든다.

  python tools/build_iso.py [--out <경로>]

## 왜 제자리로 되나
번역은 **모든 파일을 원본과 같은 크기**로 유지한다(`.EVE` 는 길이를 맞춰 채우고,
표·실행파일은 고정 필드). 그래서 ISO9660 디렉터리·LBA 를 손댈 필요가 없고,
`work/jp_files2048.json` 의 (LBA, 크기) 자리에 덮어쓰기만 하면 된다.

## ⚠️MODE 1 / 2352 B
Track 1 은 2352 B 섹터다. 유저 데이터는 `2352*lba + 16` 부터 2048 B.
**섹터를 고치면 EDC·ECC 를 다시 계산해야 한다** — 안 하면 내용과 무관하게 크래시한다
(`tools/cdmode1.py`, 규약은 무수정 원본 섹터 왕복으로 검산했다).
"""
import io, json, os, shutil, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdmode1

# ★★무수정 원본은 **안쪽 중첩 폴더**에 있다.
#   바깥 폴더의 Track 1 은 «한글판을 얹어 쓰는 자리»라 이미 덮여 있을 수 있다.
#   거기서 빌드하면 한글판 위에 또 패치하는 꼴이 되고, **xdelta 가 무효**가 된다.
SRC = ("F:/hospi/roms/ss roms/Dragon Force II - Kami Sarishi Daichi ni (Japan) (Rev A)/"
       "Dragon Force II - Kami Sarishi Daichi ni (Japan) (Rev A)/"
       "Dragon Force II - Kami Sarishi Daichi ni (Japan) (Rev A) (Track 1).bin")
SRC_SHA1 = 'a6fec3c35045555487e078bbf310d89ff636887b'      # 무수정 Track 1
BUILD = os.path.join(ROOT, 'work', 'build')
SEC = 2352
USER = 2048


def main(argv):
    out = argv[argv.index('--out') + 1] if '--out' in argv else \
        os.path.join(ROOT, 'work', 'DF2_KR (Track 1).bin')
    files = {n: (l, s) for n, l, s in
             json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))}
    todo = []
    for name in sorted(os.listdir(BUILD)):
        k = '/' + name
        if k in files:
            todo.append((k, files[k], os.path.join(BUILD, name)))
    if not todo:
        raise SystemExit('work/build/ 에 되넣을 파일이 없다 — tools/insert.py 를 먼저 돌릴 것')

    import hashlib
    m = hashlib.sha1()
    with open(SRC, 'rb') as fp:
        while True:
            b = fp.read(1 << 22)
            if not b:
                break
            m.update(b)
    if m.hexdigest() != SRC_SHA1:
        raise SystemExit('⛔소스가 무수정 원본이 아니다 (%s) — %s' % (m.hexdigest(), SRC))
    print('원본 확인 %s' % m.hexdigest())
    print('원본 복사 -> %s' % out)
    shutil.copyfile(SRC, out)
    f = open(out, 'r+b')
    nsec = 0
    for k, (lba, size), p in todo:
        d = open(p, 'rb').read()
        if len(d) != size:
            raise SystemExit('%s 크기가 %d != 원본 %d — 제자리 교체 불가' % (k, len(d), size))
        for i in range(-(-size // USER)):
            f.seek((lba + i) * SEC)
            sec = bytearray(f.read(SEC))
            sec[16:16 + USER] = d[i * USER:(i + 1) * USER].ljust(USER, b'\0')
            cdmode1.fix(sec)
            f.seek((lba + i) * SEC)
            f.write(sec)
            nsec += 1
        print('   %-18s LBA %7d  %8s B' % (k, lba, format(size, ',')))
    f.close()
    print('\n파일 %d개 / 섹터 %s개 갱신 -> %s' % (len(todo), format(nsec, ','), out))


if __name__ == '__main__':
    main(sys.argv[1:])
