# -*- coding: utf-8 -*-
"""찾아낸 «구운 그림» 스프라이트를 확대 PNG 로 뽑는다 -> `my files/그래픽추출/`

  python tools/export_gfx.py

각 대상마다 두 장을 낸다.
  `*_색.png`   CRAM 팔레트로 칠한 것 (팔레트가 어긋날 수 있다)
  `*_索引.png` 팔레트 무시하고 **인덱스만** 고대비로 — 글자 모양 확인·다시 그리기용

⚠️VDP1 VRAM 은 swap16. 좌표·크기는 커맨드 테이블에서 그대로 온다
   → `tools/vdp1_dump.py`
"""
import os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dump_state

G = os.path.join(ROOT, 'my files', '그래픽추출')

# (스테이트, 파일이름, VDP1주소, 폭, 높이, 색뱅크, 설명)
# ⛔이미 한글로 나오는 것은 «그림이 아니라 그려 넣은 글자»다 — 뽑을 필요 없다
#   (내정 연·월·주 바 144x24 = 「1년 1월 1주」가 전부 폰트로 찍힌다)
TARGETS = [
    ('내정.state',   '01_내정_오른쪽창',   0x13E40, 128, 192, 0x0080, 'DF2_NWIN.CHM #18 @0x0066CC'),
    ('소개.state1',  '03_소개_본문',       0x08000, 176, 168, 0x0000, 'DF2_NEWG.CHM 176x168 8개(나라별)'),
    ('소개.state1',  '04_소개_결정취소',   0x0B9C0, 144,  24, 0x0010, 'DF2_NEWG.CHM @0x0142F0'),
    ('지도.state',   '05_지도_국가명판',   0x08000, 112,  20, 0x0000, '미규명(런타임 합성 의심)'),
    ('지도.state',   '06_지도_나라선택',   0x0C600, 128,  32, 0x0020, 'DF2_NEWG.CHM @0x013FD4'),
    ('전투.state',   '08_전투_출진정보퇴각', 0x6E550, 64,  64, 0x0370, '미규명(LWRAM 해제본)'),
    ('전투신.state', '09_전투신_작전선택',  0x4B000, 120,  24, 0x3890, 'LWRAM 0xB4AE0 해제본'),
    ('전투신.state', '10_전투신_제1상자',   0x46440,  96,  32, 0x3870, 'LWRAM 0xB38E0 해제본'),
    ('전투신.state', '11_전투신_제2상자',   0x46A40,  96,  32, 0x3880, 'LWRAM 해제본'),
]

# 인덱스 확인용 고대비 팔레트 (0 = 투명 = 검정)
VIS = [(0, 0, 0), (255, 255, 255), (255, 80, 80), (80, 255, 80), (90, 140, 255),
       (255, 230, 60), (255, 130, 0), (0, 220, 220), (255, 0, 220), (150, 150, 150),
       (120, 60, 20), (60, 120, 60), (20, 20, 160), (200, 200, 120), (100, 0, 100), (40, 40, 40)]


def rgb555(v):
    return ((v & 0x1F) << 3, ((v >> 5) & 0x1F) << 3, ((v >> 10) & 0x1F) << 3)


def main():
    from PIL import Image
    os.makedirs(G, exist_ok=True)
    cur = None
    for st, name, addr, w, h, bank, src in TARGETS:
        if st != cur:
            dump_state.main(os.path.join(ROOT, 'my files', '새 폴더', '버그', '그래픽', st))
            cur = st
        v = open(os.path.join(ROOT, 'work', 'mem', 'VDP1_VRAM_swap.bin'), 'rb').read()
        cram = open(os.path.join(ROOT, 'work', 'mem', 'CRAM.bin'), 'rb').read()
        pal = [rgb555(struct.unpack_from('>H', cram, (((bank & 0xFFF0) + i) * 2) % len(cram))[0])
               for i in range(16)]
        for tag, p in (('색', pal), ('索引', VIS)):
            im = Image.new('RGB', (w, h))
            q = im.load()
            for y in range(h):
                for x in range(w):
                    b = v[addr + (y * w + x) // 2]
                    i = (b >> 4) if x % 2 == 0 else (b & 15)
                    q[x, y] = (0, 0, 0) if i == 0 else p[i]
            im.resize((w * 3, h * 3), Image.NEAREST).save(
                os.path.join(G, '%s_%s.png' % (name, tag)))
        print('%-22s %3dx%-3d  %s' % (name, w, h, src))
    print('\n-> %s' % G)


if __name__ == '__main__':
    main()
