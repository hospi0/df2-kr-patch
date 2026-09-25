# -*- coding: utf-8 -*-
"""**반각 필드용 한글 배정** -> `work/halfmap.json`

  python tools/halfwidth.py

## 구조 (실측)
병종명은 `BTL_MAIN.BIN` 에 **반각 1바이트**로 저장되고 화면엔 **전각으로** 그려진다.
게임은 반각 코드를 JIS X 0201 -> JIS X 0208 로 바꿔 **전각 글리프 칸**을 읽는다.
  · `0xA1~0xA5`, `0xB0` -> **구 1**(`。「」、・ー`) — ⛔번역문이 쓰는 기호라 **건드리지 않는다**
  · `0xDE`,`0xDF` -> 탁점·반탁점 (칸 없음)
  · 나머지 **55개** -> **구 5**(가타카나 `ヲ`~`ン`) — 여기가 우리 자원이다

⇒ 한글 음절 하나에 반각 코드 하나를 주고, 그 코드가 가리키는 **구 5 칸에 한글 글리프**를 넣는다.
   상한은 **55음절**. 병종명 21종은 43음절이라 들어간다.

⚠️구 5 를 덮으면 **미번역 일본어의 가타카나가 깨진다**. 사용자 확정: 신경 쓰지 않는다.
⚠️기술·마법명(60개)은 같은 코드를 공유하므로 **영문 ASCII 로 뺀다**(`tools/en_ascii.py`).
   그래야 55칸이 병종명 몫으로 남는다.
"""
import io, json, os, sys, collections, unicodedata

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import font as F
import tr_job

OUT = os.path.join(ROOT, 'work', 'halfmap.json')
SKIP_KU = (1,)                  # 구 1 로 가는 코드는 번역문이 쓰므로 제외


def usable():
    """쓸 수 있는 반각 코드 -> [(코드, 전각글자, 글리프색인)]"""
    out = []
    for c in range(0xA1, 0xE0):
        f = unicodedata.normalize('NFKC', chr(0xFF61 + c - 0xA1))
        try:
            i = F.index_of(f)
        except Exception:
            i = None
        if i is None or (i // 94 + 1) in SKIP_KU:
            continue
        out.append((c, f, i))
    return out


# ★`/0.BIN@17052` 의 반각 군주 **8명** — 대사 이름표가 이 목록을 그린다.
#   목록 순서 = `DF.BIN` rec 8,7,6,3,4,5,2,1
#     17052 ｱﾃﾞﾙ · ﾚﾆ · ﾊﾞｰﾂ · ｶﾞﾝｶﾞｽ · ｶｴﾃﾞ · ｼｪﾝ · ｻﾆｽ · ｴｰﾍﾞﾙｽ
#   ⛔예전엔 `17060` 부터 **7명**으로 잡아 `ｱﾃﾞﾙ`(아델바흐)만 일본어로 남아 있었다.
#   ⚠️칸은 8 B 간격이지만 **글자는 6 B 까지**다 — 뒤 2 B 는 종단자(`00 00`)라 덮으면 안 된다.
HERO_RECS = [8, 7, 6, 3, 4, 5, 2, 1]
HERO_OFF, HERO_STRIDE, HERO_LEN = 17052, 8, 6


def hero_names():
    """이름표용 한글 7개 (DF.BIN 번역표에서)"""
    import tr_names
    return [tr_names.NAMES.get(r, '') for r in HERO_RECS]


def covered_recs(limit=None):
    """★반각 칸 안에 «이름 전체»가 들어가는 `DF.BIN` 레코드 목록.

    화자 빈도가 높은 인물부터 칸을 채운다. 여기 못 든 인물은
    영문판 ASCII 이름을 쓴다(→ `tools/insert.py`). 그래야 깨진 글자가 안 나온다.
    """
    import json as _j, collections as _c, tr_names
    limit = limit or len(usable())
    pool = set()
    for v in tr_job.HEISYU.values():
        pool |= set(c for c in v if '가' <= c <= '힣')
    p = os.path.join(ROOT, 'work', 'eve_speaker.json')
    freq = _c.Counter(_j.load(io.open(p, encoding='utf-8')).values()) if os.path.exists(p) else _c.Counter()
    order = sorted(tr_names.NAMES, key=lambda r: -freq.get(r, 0))
    out = []
    for r in order:
        nm = tr_names.NAMES.get(r) or ''
        need = pool | set(c for c in nm if '가' <= c <= '힣')
        if nm and len(need) <= limit:
            pool = need; out.append(r)
    return out, pool


def syllables():
    """반각 필드가 쓰는 한글 음절 — 병종명 + «칸에 들어가는 인물» 전부"""
    import tr_names
    recs, pool = covered_recs()
    f = collections.Counter()
    for v in list(tr_job.HEISYU.values()) + [tr_names.NAMES[r] for r in recs]:
        for ch in v:
            if '가' <= ch <= '힣':
                f[ch] += 1
    return [c for c, _ in f.most_common()]


def build():
    slots = usable()
    syl = syllables()
    if len(syl) > len(slots):
        raise SystemExit('음절 %d개 > 쓸 수 있는 반각 코드 %d개' % (len(syl), len(slots)))
    import charmap as C
    m = {}
    for ch, (code, full, idx) in zip(syl, slots):
        ku, ten = idx // 94 + 1, idx % 94 + 1
        m[ch] = {'code': code, 'full': full, 'idx': idx,
                 'sjis': C.kuten_to_sjis(ku, ten).hex().upper()}
    return m


def enc_full(s, m, cmap):
    """★전각 SJIS 로 인코딩하되, **반각 변환이 되는 글자는 구 5 칸 코드**를 쓴다.

    게임은 이름표·병종명을 그릴 때 `DF.BIN`·`HEISYU.BIN` 의 «전각 이름»을
    **반각으로 변환**해 8×8 폰트로 찍는다(실측). 한자 칸 SJIS 는 변환 대상이 아니라
    빈칸이 되므로, 그 이름에 쓰이는 음절은 **구 5(가타카나) 칸**에 배정해야 한다.
    그러면 전각 화면·반각 화면 **둘 다 한글**로 나온다.
    """
    out = bytearray()
    for ch in s:
        if ch in m:
            out += bytes.fromhex(m[ch]['sjis'])
        elif ch in cmap:
            out += bytes.fromhex(cmap[ch]['sjis'])
        elif ch.isascii():
            out.append(ord(ch))
        else:
            out += ch.encode('cp932')
    return bytes(out)


def load():
    return json.load(io.open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}


def encode(s, m):
    """한글 -> 반각 코드 바이트. 배정에 없는 글자는 None"""
    out = bytearray()
    for ch in s:
        if ch in m:
            out.append(m[ch]['code'])
        elif ch == ' ':
            out.append(0x20)
        else:
            return None
    return bytes(out)


def main():
    m = build()
    json.dump(m, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('쓸 수 있는 반각 코드 %d개 / 병종명 음절 %d개 배정' % (len(usable()), len(m)))
    print('배정:', ''.join(sorted(m, key=lambda c: m[c]['code'])))
    bad = [v for v in tr_job.HEISYU.values() if encode(v, m) is None]
    print('인코딩 실패 이름:', bad or '없음')
    print('-> %s' % OUT)


if __name__ == '__main__':
    main()
