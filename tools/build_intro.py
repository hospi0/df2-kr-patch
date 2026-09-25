# -*- coding: utf-8 -*-
"""소개 화면 본문 8장(`DF2_NEWG.CHM` 176×168)을 한글로 굽는다

  python tools/build_intro.py            # 미리보기 PNG (work/intro/)
  python tools/build_intro.py --write    # `work/build_chm/DF2_NEWG.CHM` 에 반영

## 판 구조 (실측)
```
나라명   y  2~16 (15 px)  x1~     ← 장식 글자
군주명   y 20~43 (24 px)  x12~    ← 더 큰 장식 글자
본문     y 58 부터 14 px 간격 8줄, x16~159 = 144 px = **전각 12자**
```
바탕은 **전부 투명(인덱스 0)** 이다 — 무늬는 뒤 VDP2 배경이라 건드릴 게 없다.
본문 색은 인덱스 **12** 한 가지, 제목은 세로 그라데이션이라 **15** 로 통일한다.

## 폰트
* 본문 = 게임 폰트 `SATURN.F12` 12×12 (다른 화면과 결이 같다)
* 제목 = **나눔명조 ExtraBold** 를 1bpp 로 찍는다 (사용자 선택, 2026-08-24)
  ⚠️안티는 못 쓴다(16색 인덱스) → 임계값으로 자른다

## 원문
5개국은 실기 스샷에서, 못 본 2개국(문팰리스·트리스탄)은 **영문패치 멤버를 풀어서** 읽었다.
`DF2_NEWG.CHM` 의 영문판 멤버는 전부 리터럴이다 → `tools/dve.py`
"""
import io, json, os, struct, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dve

W, H = 176, 168
INK_BODY, INK_TITLE = 12, 15
# ★본문 글자에 두르는 «어두운 테두리». 팔레트가 16단계 회색 계단이라
#   1 = (16,16,16) 이 거의 검정이다. 0 은 **투명**이라 테두리로 못 쓴다.
#   배경(뒤 VDP2 바위 무늬)과 섞여 안 읽히는 걸 막는다 (2026-08-24 실기 요청)
INK_EDGE = 1
BODY_Y, BODY_STEP, BODY_X = 58, 14, 16
T1 = dict(y=1, x=1, size=18)      # 나라명
T2 = dict(y=18, x=12, size=28)    # 군주명
MJ = os.path.join('C:/', 'claude', 'utils', 'font', 'nanum-myeongjo',
                  'NanumMyeongjoExtraBold.ttf')

# 멤버번호: (나라명, 군주명, 본문 8줄 — 한 줄 전각 12자 이하)
PAGES = {
    7: ('하이랜드 왕국', '에벨스', [
        ' 레전드라 대륙', '에서 가장 오랜', '역사를 지닌 나라.',
        ' 현 국왕 에벨스는', '일찍 부모를 잃고', '세 누나 손에 자랐다.',
        ' 그래서 부관인 누나', '시린에겐 마음이 복잡.']),
    9: ('트래드노아 왕국', '사니스', [
        ' 마법이 근간인 나라.', ' 현 국왕은 행방불명', '인 아버지의 대리로',
        '왕좌에 올랐다.', ' 어려서 실수도 많지만', '타고난 솔직함으로 신하',
        '들의 사랑을 받는다.', ' 부관은 스승 셰퍼드.']),
    11: ('붉은 숲의 당', '셴', [
        ' 현왕의 탄압에 맞선', '의적들이 결성한', '의용군의 젊은 두령.',
        ' 악정에 시달리는', '민중에게서 절대적인', '지지를 받고 있다.',
        ' 부관은 쌍둥이 요정', '라이라와 리리.']),
    13: ('이즈모국', '카에데', [
        ' 의례를 중시하는', '사무라이와 닌자의 나라', ' 현왕 카에데는 다소',
        '경솔하나 무용을 인정', '받아 후계자가 됐다.', ' 분방함과 카리스마에',
        '끌리는 자가 많다.', ' 부관은 조언역 칸스케']),
    15: ('보자크국', '강가스', [
        ' 산간에 자리한 나라.', ' 독자적인 생활양식을', '지녀 타국과의 접촉은',
        '거의 없다.', ' 족장 강가스는 기개', '있는 자로 이름 높다.',
        ' 부관은 동족의 여성', '세스가 맡고 있다.']),
    17: ('반란군', '바츠', [
        ' 귀인이라 불리며', '두려움을 사는 도굴족과', '인간 사이에서 태어남.',
        ' 출생을 한탄하며 고독', '을 즐긴다.', ' 도굴과 인간의 피가',
        '빚는 숙명에 휘둘린다.', ' 부관은 다리오.']),
    19: ('문팰리스 왕국', '레니', [
        ' 아름다운 숲과 호수로', '이름난 엘프의 나라.', ' 허나 평화와 자연은',
        '이웃 트리스탄에 짓밟혀', '신음하고 있다.', ' 그래서 여왕 레니는',
        '이름난 무인 클리프트의', '조언에 기대고 있다.']),
    21: ('트리스탄 제국', '아델바흐', [
        ' 기계 군단으로 이름난', '나라. 자원을 찾아', '주변국을 침공해 왔다.',
        ' 현 황제 아델바흐는', '실험 실패로 처자를', '잃었다.',
        ' 부관은 노련한 군략가', '비요른이 맡고 있다.']),
}


def halfglyph(f, ch):
    """반각 8×12 글리프 -> 12줄 × 8비트 문자열 (`.` `,` 같은 부호용)"""
    import font as F
    rows = F.half_rows(f, ord(ch))
    return [format(r, '08b') for r in rows]


def sysglyph(f, cm, ch):
    i = cm[ch]['idx']
    b = f[160 * 12 + i * 18: 160 * 12 + i * 18 + 18]
    bits = ''.join(format(x, '08b') for x in b)
    return [bits[y * 12:(y + 1) * 12] for y in range(12)]


def title_bitmap(text, size, thr=110):
    """나눔명조를 1bpp 로 -> (폭, 높이, [[0/1]])"""
    from PIL import Image, ImageDraw, ImageFont
    fo = ImageFont.truetype(MJ, size)
    im = Image.new('L', (W * 2, size * 2), 0)
    d = ImageDraw.Draw(im)
    d.text((0, 0), text, 255, font=fo)
    bb = im.getbbox()
    if not bb:
        return 0, 0, []
    im = im.crop((0, bb[1], bb[2], bb[3]))
    px = im.load()
    return im.width, im.height, [[1 if px[x, y] > thr else 0
                                  for x in range(im.width)] for y in range(im.height)]


def build(mid, f, cm):
    name, ruler, body = PAGES[mid]
    g = [[0] * W for _ in range(H)]
    for cfg, s in ((T1, name), (T2, ruler)):
        w, h, bm = title_bitmap(s, cfg['size'])
        for y in range(h):
            for x in range(w):
                if bm[y][x]:
                    X, Y = cfg['x'] + x, cfg['y'] + y
                    if 0 <= X < W and 0 <= Y < H:
                        g[Y][X] = INK_TITLE
    txt = [[0] * W for _ in range(H)]          # 본문만 따로 그려 테두리를 만든다
    for k, line in enumerate(body[:8]):
        for j, ch in enumerate(line[:12]):
            if ch == ' ':
                continue
            if ch.isascii():
                gl, gw, ox = halfglyph(f, ch), 8, 2   # ★부호는 반각 8×12 (칸 가운데)
            elif ch in cm:
                gl, gw, ox = sysglyph(f, cm, ch), 12, 0
            else:
                print('   ⚠️#%d %d행 폰트에 없는 글자 %r' % (mid, k + 1, ch)); continue
            for dy in range(12):
                for dx in range(gw):
                    if gl[dy][dx] == '1':
                        X, Y = BODY_X + j * 12 + ox + dx, BODY_Y + k * BODY_STEP + dy
                        if 0 <= X < W and 0 <= Y < H:
                            txt[Y][X] = 1
    # 테두리 먼저(8이웃), 그 위에 글자 — 글자를 덮지 않게 순서가 중요하다
    for y in range(H):
        for x in range(W):
            if not txt[y][x]:
                continue
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    Y, X = y + dy, x + dx
                    if 0 <= X < W and 0 <= Y < H and not txt[Y][X] and g[Y][X] == 0:
                        g[Y][X] = INK_EDGE
    for y in range(H):
        for x in range(W):
            if txt[y][x]:
                g[y][x] = INK_BODY
    return g


def main():
    from PIL import Image
    write = '--write' in sys.argv
    f = open(os.path.join(ROOT, 'work', 'build', 'SATURN.F12'), 'rb').read()
    cm = json.load(io.open(os.path.join(ROOT, 'work', 'build', 'charmap.json'), encoding='utf-8'))
    out = os.path.join(ROOT, 'work', 'intro')
    os.makedirs(out, exist_ok=True)
    made = {}
    for mid in PAGES:
        over = [(i + 1, l, len(l)) for i, l in enumerate(PAGES[mid][2]) if len(l) > 12]
        if over:
            print('★#%d 12자 초과: %s' % (mid, over))
        made[mid] = build(mid, f, cm)

    src = os.path.join(ROOT, 'work', 'build_chm', 'DF2_NEWG.CHM')
    if not os.path.exists(src):
        src = os.path.join(ROOT, 'work', 'jp', 'DF2_NEWG.CHM')
    d = open(src, 'rb').read()
    offs, end = dve.members(d)
    for mid, g in made.items():
        m = d[offs[mid]:end[offs[mid]]]
        col = struct.unpack_from('>H', m, 10)[0]
        pal = [struct.unpack_from('>H', m, 16 + i * 2)[0] for i in range(col)]

        def c(v):
            return ((v & 0x1F) << 3, ((v >> 5) & 0x1F) << 3, ((v >> 10) & 0x1F) << 3)
        im = Image.new('RGB', (W, H))
        q = im.load()
        for y in range(H):
            for x in range(W):
                i = g[y][x]
                q[x, y] = (16, 16, 16) if i == 0 else c(pal[i])
        im.resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(out, 'intro_%d.png' % mid))
    print('미리보기 -> work/intro/')

    if not write:
        print('넣으려면 --write')
        return
    body = {i: d[o:end[o]] for i, o in enumerate(offs)}
    for mid, g in made.items():
        old = body[mid]
        col = struct.unpack_from('>H', old, 10)[0]
        body[mid] = old[:16 + col * 2] + dve.pack(g)
        print('#%-3d %6d -> %6d B (%+d)' % (mid, len(old), len(body[mid]),
                                            len(body[mid]) - len(old)))
    order = sorted(range(len(offs)), key=lambda i: (offs[i], i))
    seen, pos, newoff, blob = {}, len(offs) * 4, {}, bytearray()
    for i in order:
        if offs[i] in seen:
            newoff[i] = seen[offs[i]]; continue
        seen[offs[i]] = pos; newoff[i] = pos
        blob += body[i]; pos += len(body[i])
    res = b''.join(struct.pack('>I', newoff[i]) for i in range(len(offs))) + bytes(blob)
    open(os.path.join(ROOT, 'work', 'build_chm', 'DF2_NEWG.CHM'), 'wb').write(res)
    print('DF2_NEWG.CHM %d -> %d B / %d섹터' % (len(d), len(res), -(-len(res) // 2048)))


if __name__ == '__main__':
    main()
