# -*- coding: utf-8 -*-
"""★타이틀 부제 «－神去りし大地に－» → «－신이 떠난 대지에－» (2026-12-22 다시, 하스피 «타이틀화면 한글화 ㄱ»)

  python tools/build_title.py            # 미리보기 work/logo/t_*.png
  python tools/build_title.py --write    # work/tmp1222/build/DF2_LOGO.CHM (멤버 #0 제자리, 파일 크기 그대로)

2026-10-26 엔 압축을 못 풀어 «리터럴로 키우기»만 가능해 중단했다(로더가 원래 크기만 읽는 위험).
이번엔 압축 풀기를 0.BIN 0x06013194 디스어셈블로 확정(tools/dve_codec.py, 타이틀 스테이트 화면과 화소 0 차이 —
⚠️VDP2 VRAM 덤프는 2바이트씩 순서가 뒤집혀 있다) → 98행부터만 다시 압축해 원래 멤버 자리 안에 넣는다.
빈 판: 띠(98~105행) x 116~195 의 검은 글자(0xFE)를 «같은 열 띠 화소»로 메움 → 한글(Galmuri7) 0xFE 로.
"""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
sys.path.insert(0, r'C:\claude\project\dragonmastersilk-kr-patch\tools')
import dve, dve_codec as D, bdf as GB

X0, Y0, X1, Y1 = 116, 98, 195, 105
INK = 0xFE
TEXT = '신이 떠난 대지에'
FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri9.bdf'   # 12-22: Galmuri7 은 7행이라 «지»가 «찌»처럼 뭉개짐 → 9행(띠 97~105행)
ROW0 = 98


def load():
    chm = open(os.path.join(ROOT, 'work', 'jp', 'DF2_LOGO.CHM'), 'rb').read()
    offs, end = dve.members(chm)
    m = chm[offs[0]:end[offs[0]]]
    return chm, offs, m, D.decode(m)


def plate(rows):
    new = [r[:] for r in rows]
    for x in range(X0, X1 + 1):
        good = [rows[y][x] for y in range(Y0, Y1 + 1) if rows[y][x] != INK]
        for y in range(Y0, Y1 + 1):
            if rows[y][x] != INK: continue
            if good:   # 같은 열 가장 가까운 띠 화소
                c = min(((abs(yy - y), rows[yy][x]) for yy in range(Y0, Y1 + 1) if rows[yy][x] != INK))[1]
            else:      # 열 전체가 글자 → 같은 줄 가장 가까운 화소
                c = next(rows[y][xx] for d in range(1, 20) for xx in (x - d, x + d) if rows[y][xx] != INK)
            new[y][x] = c
    return new


def draw(rows):
    new = [r[:] for r in rows]
    F = GB.Font(FONT)
    gl = [F.draw(ch) for ch in TEXT]; sp = 0
    tw = sum(a for _, a in gl) + sp * (len(gl) - 1)
    ox = (X0 + X1 + 1 - tw) // 2; oy = 98 - 2       # 잉크 행 2~10 → 화면 98~106 (12-22 하스피 «전체적으로 한 도트 내려» — 줄표 행 102 와 글자 가운데가 맞음)
    for pts, adv in gl:
        for gx, gy in pts:
            assert X0 <= ox + gx <= X1 and Y0 <= oy + gy <= Y1 + 1, ('상자 밖', gx, gy)
            new[oy + gy][ox + gx] = INK
        ox += adv + sp
    return new


def png(r, rows, path, crop=None, scale=1):
    from PIL import Image
    pal = [(((c) & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in r['pal']]
    im = Image.new('RGB', (r['w'], r['h'])); im.putdata([pal[p] for row in rows for p in row])
    if crop: im = im.crop(crop)
    im = im.resize((im.width * scale, im.height * scale), Image.NEAREST); im.save(path); return im


def main():
    from PIL import Image
    chm, offs, m, r = load()
    pl = plate(r['rows']); new = draw(pl)
    out = os.path.join(ROOT, 'work', 'logo')
    cr = (96, 88, 224, 116)
    a = png(r, r['rows'], os.path.join(out, 't_a.png'), cr, 6); b = png(r, pl, os.path.join(out, 't_b.png'), cr, 6); c = png(r, new, os.path.join(out, 't_c.png'), cr, 6)
    z = Image.new('RGB', (a.width, a.height * 3 + 12), (80, 0, 80)); z.paste(a, (0, 0)); z.paste(b, (0, a.height + 6)); z.paste(c, (0, 2 * a.height + 12))
    z.save(os.path.join(out, 't_원본_빈판_한글_x6.png'))
    png(r, new, os.path.join(out, 't_전체_x2.png'), None, 2)
    if '--write' in sys.argv:
        w, h, f3, ncol, xr = D.header(m)
        p, buf, dic, r12, valid = D.decode_state(m, ROW0)
        body = m[:p] + D.encode_rows(new[ROW0:], w, f3, xr, buf, dic, r12, valid)
        assert D.decode(body)['rows'] == new, '왕복 불일치'
        assert len(body) <= len(m), ('자리 넘침', len(body), len(m))
        body += bytes(len(m) - len(body))
        d = bytearray(chm); d[offs[0]:offs[0] + len(m)] = body
        assert len(d) == len(chm)
        dst = os.path.join(ROOT, 'work', 'tmp1222', 'build', 'DF2_LOGO.CHM')
        open(dst, 'wb').write(d)
        print('DF2_LOGO.CHM #0 %d B (원래 %d) 왕복 ✅ 파일 크기 그대로 -> %s' % (len(body.rstrip(b'\0')), len(m), dst))
    print('-> work/logo/t_원본_빈판_한글_x6.png · t_전체_x2.png')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
