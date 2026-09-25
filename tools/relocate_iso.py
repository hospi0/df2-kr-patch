# -*- coding: utf-8 -*-
"""ISO 파일 배치를 바꿔 `DF2_NWIN.CHM` 을 키운다 (내정 버튼 한글화용)

  python tools/relocate_iso.py [--out <경로>]

## 왜 필요한가
버튼 10개를 «리터럴 DVE»로 다시 넣으면 `DF2_NWIN.CHM` 이 342,760 -> 348,284 B
(168 -> **171섹터**)가 된다. 그런데 바로 뒤 `FACEDATA.CHM` 이 붙어 있어 자리가 없다.

## ⛔`/SDDRVSA.209` 를 지우면 «부팅 불가»다 (2026-08-24 실기)
영문판에는 그 파일이 없어서 «안 쓰는 파일»이라고 판단했는데 **틀렸다.**
지우자마자 부팅 화면에서 `GFS Error -9 : SDDRVSA.209` 로 멈춘다.
영문판은 그 파일을 «지운» 게 아니라 로더까지 같이 고친 것으로 보인다.
⇒ **파일은 하나도 지우지 않는다.**

## 배치 (뒤로 3섹터씩 밀고, 마지막 한 파일만 꼬리로 통째 이동)
```
DF2_NWIN.CHM  182971  168 -> 171섹터 (그 자리에서 확장)
FACEDATA.CHM  183139 -> 183142   (+3)
DF2_NEWG.CHM  183306 -> 183309   (+3)
MUS_TONE.BIN  183464 -> 183467   (+3)
MUS_SEQ.BIN   183621 -> 183624   (+3)
0.BIN         183772 -> 183775   (+3)
BT_BG06A.BIN  183865 -> 258065   (꼬리 빈 150섹터로 — 여기서 연쇄가 끝난다)
```
⚠️섹터를 옮기면 **헤더(MSF)와 EDC/ECC 를 다시 만들어야 한다** — 안 하면 내용과 무관하게
   크래시한다 → [[feedback_gdm_build_and_font]]
"""
import io, json, os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdmode1

SEC, USER = 2352, 2048
SYNC = b'\x00' + b'\xff' * 10 + b'\x00'

# (파일, 새 LBA) — 원본 LBA 는 `work/jp_files2048.json` 에서 읽는다
PLAN = [
    # ★실험(2026-08-24): 크래시가 «크기» 탓인지 «꼬리 LBA» 탓인지 가른다.
    #   `DF2_SPEE.CHM` 을 **제자리(189824)에 두고 크기만** 35 -> 38섹터로 늘리고,
    #   바로 뒤 `NSY_BG01.DVE`(32섹터)를 꼬리로 비켜 준다.
    #   여전히 죽으면 «크기», 멀쩡하면 «꼬리 LBA» 가 원인이다.
    ('/NSY_BG01.DVE', 258146),
    # ⛔지난 시도: `DF2_SPEE.CHM` 을 꼬리 258146 으로 옮겼더니 VS 화면 뒤 크래시.
    #   70,416 -> 75,832 B (35 -> 38섹터)로 늘렸더니 VS 화면 다음에서 크래시했다.
    #   로더가 «원래 크기»만큼만 읽는 것으로 보인다 — 커진 만큼 뒤 멤버(#8~#16)가
    #   잘려 나간다. 그림은 잘 나오는데 그 뒤 단계에서 죽는 게 지문.
    #   ⇒ 이 파일을 고치려면 **원본과 같은 크기 안에** 넣어야 한다(코덱 필요).
    ('/BT_BG06A.BIN', 258065),
    ('/0.BIN', 183819),
    ('/MUS_SEQ.BIN', 183668),
    ('/MUS_TONE.BIN', 183511),
    ('/DF2_NEWG.CHM', 183313),
    ('/FACEDATA.CHM', 183146),
]


def bcd(n):
    return ((n // 10) << 4) | (n % 10)


def put_sector(f, lba, data):
    """LBA 자리에 MODE1 섹터를 새로 만들어 쓴다 (헤더·EDC·ECC 포함)"""
    frame = lba + 150
    sec = bytearray(SEC)
    sec[0:12] = SYNC
    sec[12] = bcd(frame // (75 * 60))
    sec[13] = bcd((frame // 75) % 60)
    sec[14] = bcd(frame % 75)
    sec[15] = 1
    sec[16:16 + USER] = data.ljust(USER, b'\x00')
    cdmode1.fix(sec)
    f.seek(lba * SEC)
    f.write(bytes(sec))


def read_file(f, lba, size):
    out = bytearray()
    for i in range(-(-size // USER)):
        f.seek((lba + i) * SEC + 16)
        out += f.read(USER)
    return bytes(out[:size])


def dir_sectors(f):
    f.seek(16 * SEC + 16)
    pvd = f.read(USER)
    assert pvd[1:6] == b'CD001'
    rec = pvd[156:156 + 34]
    lba = struct.unpack_from('<I', rec, 2)[0]
    size = struct.unpack_from('<I', rec, 10)[0]
    return [lba + i for i in range(-(-size // USER))]


def main(argv):
    out = argv[argv.index('--out') + 1] if '--out' in argv else \
        os.path.join(ROOT, 'work', 'DF2_KR (Track 1).bin')
    # ★새로 만든 `.CHM` 은 «크기가 커진» 파일이다 — 원본을 읽어 옮기면 안 된다
    #   (2026-08-24: `DF2_NEWG.CHM` 을 한글로 바꿔 놓고 여기서 원본을 옮겨 헛빌드했다)
    big = {}
    for n in ('/DF2_NWIN.CHM', '/DF2_NEWG.CHM', '/DF2_SPEE.CHM'):
        p = os.path.join(ROOT, 'work', 'build_chm', n.lstrip('/'))
        if os.path.exists(p):
            big[n] = open(p, 'rb').read()
    files = {n: (l, s) for n, l, s in
             json.load(io.open(os.path.join(ROOT, 'work', 'jp_files2048.json'), encoding='utf-8'))}
    f = open(out, 'r+b')

    # 1) 옮길 파일을 **먼저 전부 읽어 둔다** (겹쳐 쓰기 방지)
    blob = {n: (big[n] if n in big else read_file(f, *files[n])) for n, _ in PLAN}
    for n, lba in PLAN:
        d = blob[n]
        for i in range(-(-len(d) // USER)):
            put_sector(f, lba + i, d[i * USER:(i + 1) * USER])
        print('%-16s LBA %6d -> %6d  (%3d섹터)' % (n, files[n][0], lba, -(-len(d) // USER)))

    # 2) 제자리에서 커지는 CHM (`DF2_NWIN.CHM`)
    for n, b in big.items():
        if n in dict(PLAN):
            continue
        lba = files[n][0]
        for i in range(-(-len(b) // USER)):
            put_sector(f, lba + i, b[i * USER:(i + 1) * USER])
        print('%-16s LBA %6d   %d B (%d섹터, 원래 %d)'
              % (n, lba, len(b), -(-len(b) // USER), -(-files[n][1] // USER)))

    # 3) 디렉터리 레코드
    newlba = dict(PLAN)
    newsize = {}
    for n, b in big.items():
        newlba.setdefault(n, files[n][0])
        newsize[n] = len(b)
    done = set()
    for ds in dir_sectors(f):
        f.seek(ds * SEC + 16)
        data = bytearray(f.read(USER))
        pos, changed = 0, False
        while pos < len(data):
            n = data[pos]
            if n == 0:
                break
            nl = data[pos + 32]
            nm = '/' + data[pos + 33:pos + 33 + nl].split(b';')[0].decode('ascii', 'replace')
            if nm in newlba:
                struct.pack_into('<I', data, pos + 2, newlba[nm])
                struct.pack_into('>I', data, pos + 6, newlba[nm])
                if nm in newsize:
                    struct.pack_into('<I', data, pos + 10, newsize[nm])
                    struct.pack_into('>I', data, pos + 14, newsize[nm])
                changed = True
                done.add(nm)
            pos += n
        if changed:
            put_sector(f, ds, bytes(data))
    f.close()
    miss = set(newlba) - done
    print('\n디렉터리 반영 %d개 / 못 찾은 것 %s' % (len(done), miss or '없음'))


if __name__ == '__main__':
    main(sys.argv[1:])
