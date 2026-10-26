# -*- coding: utf-8 -*-
"""번역문을 원본 파일에 **제자리로** 되넣는다 -> `work/build/<파일>`

  python tools/insert.py

입력 = `work/kr_text.json`(번역) + `work/build/charmap.json`(한글→SJIS)
      + `work/onebyte.json`(`.EVE` 1바이트 표)

## 파일 갈래별 규약 (실측)
| 갈래 | 자리 | 패딩 |
|---|---|---|
| `.EVE` | `off` 부터 `len` 바이트, **`off+len` 에 종단자**(`end`) | ⚠️`0x00` 은 종단자다 → **전각 공백**으로 채운다 |
| 이름·설명 표 | `off` 부터 `max` 바이트 고정 필드 | `0x00` |
| 실행파일 대사·리터럴 | `off` 부터 `max` 바이트, 뒤에 `00 00 00 09` 구분자 | `0x00` |

★`.EVE` 는 **길이를 정확히 맞춰야 한다** — 짧게 쓰고 남기면 그 바이트가
  «바이트코드로 실행»된다. 그래서 종단자 앞까지 공백으로 채운다.

## 1바이트 사용자표
`.EVE` 코드 `0x40~0x7F`(표 A) / `0xA0~0xDF`(표 B) 는 실행 파일 안의 표를 본다.
⚠️**사본이 셋**이다(`NAI_MAIN`·`SPE_MAIN`·`TA_MAIN`) → `tools/eve.py` COPIES. 셋 다 고친다.
"""
import io, json, os, re, sys, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charmap as C
import eve as E
import onebyte as O
import tables as _TB

JP = os.path.join(ROOT, 'work', 'jp')
OUT = os.path.join(ROOT, 'work', 'build')
CTRL = re.compile(r'<([0-9A-F]{2})>')
PAD_EVE = '　'


def load(name):
    p = os.path.join(ROOT, 'work', name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else []


def path(f):
    return os.path.join(JP, f.lstrip('/'))


def eve_tables():
    """새 1바이트 표 -> (표A 64자, 표B 64자)"""
    d = json.load(io.open(os.path.join(ROOT, 'work', 'onebyte.json'), encoding='utf-8'))
    return d['A'], d['B']


def enc_eve_pieces(s, cmap, ra, rb):
    """번역문 -> [(바이트, 1바이트표로 줄인 글자인가)] 조각 목록"""
    out = []
    for p in re.split(r'(<[0-9A-F]{2}>)', O.eve_norm(C.norm(s))):
        m = CTRL.fullmatch(p)
        if m:
            out.append((bytes([int(m.group(1), 16)]), False)); continue
        for ch in p:
            if ch in ra or ch in rb:
                # ★같은 글자를 2 B 로도 쓸 수 있으면 «늘릴 수 있는 조각»이다
                two = (bytes.fromhex(cmap[ch]['sjis']) if ch in cmap
                       else (ch.encode('cp932') if len(ch.encode('cp932')) == 2 else None))
                out.append((bytes([ra[ch] if ch in ra else rb[ch]]), two))
            elif ch in cmap:
                out.append((bytes.fromhex(cmap[ch]['sjis']), None))
            else:
                out.append((ch.encode('cp932'), None))
    return out


def enc_eve(s, cmap, ra, rb):
    """번역문 -> `.EVE` 바이트 (가장 짧은 인코딩). 표에 있으면 1 B, 없으면 SJIS 2 B."""
    return b''.join(p for p, _ in enc_eve_pieces(s, cmap, ra, rb))


def enc_eve_fill(s, cmap, ra, rb, size):
    """★남는 바이트를 «패딩»이 아니라 **글자 자체를 2 B 로 늘려서** 메운다.

    `.EVE` 는 문자열 길이가 고정이라 남는 바이트를 채워야 한다. 그런데 1바이트
    공백으로 채우면 **남는 바이트 수가 그대로 화면 칸 수**가 되어, 짧은 번역일수록
    창을 잡아먹는다 — 1줄짜리 대사가 4줄이 되어 **창이 화면 밖으로 잘렸다**
    (회견 화면에서 의견이 안 보였다. 2026-08-23 실기).

    같은 글자를 1 B(표) 대신 2 B(SJIS)로 쓰면 **화면은 그대로인데 1 B 를 더 먹는다.**
    그래서 뒤에서부터 필요한 만큼 늘리면 패딩이 사라진다.
    """
    pcs = enc_eve_pieces(s, cmap, ra, rb)
    cur = sum(len(p) for p, _ in pcs)
    need = size - cur
    if need > 0:
        for i in range(len(pcs) - 1, -1, -1):
            if need <= 0:
                break
            p, two = pcs[i]
            if two and len(p) == 1:
                pcs[i] = (two, None); need -= 1
    return b''.join(p for p, _ in pcs), max(0, need)


def main():
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    cmap = C.load()
    ta, tb = eve_tables()
    ra = {c: 0x40 + i for i, c in enumerate(ta) if c}
    rb = {c: 0xA0 + i for i, c in enumerate(tb) if c}
    os.makedirs(OUT, exist_ok=True)
    buf, stat = {}, collections.Counter()

    def get(f):
        if f not in buf:
            buf[f] = bytearray(open(path(f), 'rb').read())
        return buf[f]

    _o = {}

    def orig(f):
        """무수정 원본 — 앞 문자열이 덮어쓴 자리를 «원문»으로 오인하면 안 된다"""
        if f not in _o:
            _o[f] = open(path(f), 'rb').read()
        return _o[f]

    # ── 1바이트 사용자표 (사본 3개)
    for f, (oa, ob) in E.COPIES.items():
        d = get(f)
        for off, tbl in ((oa, ta), (ob, tb)):
            for i, ch in enumerate(tbl):
                if not ch:
                    continue
                s = (bytes.fromhex(cmap[ch]['sjis']) if ch in cmap else ch.encode('cp932'))
                d[off + i * 2:off + i * 2 + 2] = s
        stat['표'] += 1

    # ── `.EVE`
    over = []
    for r in load('eve_text.json'):
        k = '%s#%d' % (r['file'], r['idx'])
        if k not in kr:
            continue
        b = enc_eve(kr[k], cmap, ra, rb)
        if len(b) > r['len']:
            over.append((k, len(b), r['len'])); continue
        b, _ = enc_eve_fill(kr[k], cmap, ra, rb, r['len'])   # ★남는 자리를 글자로 메운다
        # ★★패딩은 **2바이트 전각 공백**으로 채운다 (2026-08-23 실기 버그)
        #   1바이트 표의 공백으로 채우면 «남는 바이트 수 = 화면 칸 수»가 되어
        #   짧은 번역일수록 창을 잡아먹는다. `/SPEECH01.EVE#422` 는 예산 59 B 에
        #   번역 16 B → 공백 43칸 → 1줄짜리 대사가 **4줄**이 됐다.
        #   창은 3줄이라 넘치면 창이 아래로 밀려 **화면 밖으로 잘린다**
        #   (회견 화면에서 의견이 안 보이거나 마지막 한 줄만 보였다).
        #   SJIS 2바이트로 채우면 같은 바이트로 **칸 수가 절반**이 된다.
        n = r['len'] - len(b)
        one = ra.get(PAD_EVE) or rb.get(PAD_EVE)      # 1바이트 표의 전각 공백
        fill = PAD_EVE.encode('cp932') * (n // 2)     # 2 B 짜리로 최대한
        if n % 2:                                     # 홀수 한 바이트만 표 코드로
            fill = (bytes([one]) if one is not None else b'\x20') + fill
        b = b + fill
        b = b + bytes(r['len'] - len(b)) if len(b) < r['len'] else b
        d = get(r['file'])
        d[r['off']:r['off'] + r['len']] = b
        stat['EVE'] += 1

    # ── 이름·설명 표 / 전투 대사
    import halfwidth as _H
    _hm = _H.load()
    HALF_FILES = ('/DF.BIN', '/HEISYU.BIN')     # ★이름표·병종명은 «반각 변환»을 거친다
    # ★인물명은 **전부 한글**로 둔다(사용자 확정).
    #   반각 55칸에 드는 47명은 `enc_full` 이 구 5 칸 코드를 써서 **이름표까지 한글**이 되고,
    #   나머지는 한자 칸 코드라 전각 화면만 한글이고 **이름표는 빈칸**이 된다.
    #   ⛔영문 이식은 쓰지 않는다 — 전각 화면까지 영문이 되기 때문.
    for r in load('table_text.json'):
        k = ('%s#%d' % (r['file'], r['rec']) if 'BT_MSG' in r['file']
             else '%s#%d.%s' % (r['file'], r['rec'], r['field']))
        if k not in kr:
            continue
        if r['file'] in HALF_FILES and _hm:
            b = _H.enc_full(C.norm(kr[k]), _hm, cmap)
        else:
            b = C.encode_sjis(kr[k].replace('|', chr(10)), cmap)
        # ★★★필드 폭은 **`tables.LAYOUT` 을 믿는다** — `table_text.json` 의 `max` 가
        #   아니다. 그 json 은 «옛 LAYOUT(desc2 58 B·kind 26 B)» 으로 뽑아 둔
        #   낡은 산출물이라, 그대로 쓰면 NUL 패딩이 레코드 꼬리의 **수치 블록**
        #   (`0x7E~0x91`, 장착 가능 직업 마스크 등)을 다시 0 으로 민다.
        #   ⛔세션6에서 고친 「장비를 아무에게도 못 넘긴다」 버그가 그렇게 되살아났다
        #   (도구만 고치고 중간 json 을 재생성하지 않았다) → [[feedback_stale_intermediate_json]]
        mx = r['max']
        _L = _TB.LAYOUT.get(r['file'])
        if _L:
            for _fn, _fo, _fl in _L[2]:
                if _fn == r.get('field'):
                    mx = min(mx, _fl); break
        if r['file'] == '/JOB.BIN':
            # ★★★JOB.BIN = 192 B 묶음 × 17 — 이름 18 B × 10(+0x00~0xB3) + «성장률 u16 × 6»(+0xB4~0xBF: HP MP Str Def Int Bld)
            #   예전엔 `max` 가 «다음 문자열까지»라 묶음 마지막 이름이 성장률 12 B 를 0 으로 밀었다
            #   → 레벨이 올라도 Bld 만 오름(2026-10-26 하스피 실기, 스테이트 램 0x06052C10 로 확인)
            rel = r['off'] % 192
            mx = min(mx, rel // 18 * 18 + 18 - rel, 0xB4 - rel)
        if len(b) > mx:
            over.append((k, len(b), mx)); continue
        d = get(r['file'])
        d[r['off']:r['off'] + mx] = b + bytes(mx - len(b))
        stat['표문자열'] += 1

    # ── 실행 파일
    # ⚠️`exe_msg` 와 `exe_text` 는 **같은 자리를 다른 max 로** 들고 있다.
    #   그대로 둘 다 쓰면 큰 쪽의 NUL 패딩이 **뒤 문자열을 지운다**(53행이 빈칸이 됐다).
    #   ⇒ 오프셋마다 «가장 작은 max» 로, **한 번만** 쓴다.
    slot = {}
    for name in ('exe_msg.json', 'exe_text.json', 'extra.json'):
        for r in load(name):
            k = '%s@%d' % (r['file'], r['off'])
            if k not in kr:
                continue
            if k not in slot or r['max'] < slot[k][2]:
                slot[k] = (r['file'], r['off'], r['max'])

    # ── ★★«남의 몸통 안에서 시작하는» 항목을 버린다 (2026-08-23 실기 버그)
    #   추출기가 긴 문자열의 **꼬리**를 따로 한 항목으로도 잡아 뒀다
    #   (`돌아가기|신규연구|목록선택|재료일람` 안의 `재료일람`).
    #   둘 다 되넣으면 꼬리 번역이 몸통 «한가운데»에 또 찍혀
    #   화면에 `재재료일람`·`동료동료가`·`기꺼이기꺼` 처럼 글자가 겹쳐 나온다.
    #   ⇒ 몸통만 쓴다. 판정은 «오프셋 포함»으로 → [[feedback_shared_suffix_string]]
    byf = {}
    for k, (f, off, mx) in slot.items():
        byf.setdefault(f, []).append((off, mx, k))
    inner = set()
    for f, rows in byf.items():
        rows.sort()
        for i, (o, m, k) in enumerate(rows):
            if k in inner:
                continue
            for o2, m2, k2 in rows[i + 1:]:
                if o2 >= o + m:
                    break
                inner.add(k2)
    for k in inner:
        del slot[k]
    stat['겹침제외'] = len(inner)

    for k, (f, off, mx) in sorted(slot.items(), key=lambda x: (x[1][0], x[1][1])):
        # ★원문 «맨 앞의 제어 바이트»는 문자열의 일부다(국가명은 0x01~0x08 로 시작).
        #   번역문이 빠뜨리면 그 바이트가 지워져 **첫 글자가 통째로 밀린다**
        #   (실기에서 「하이랜드 왕국」 첫 글자가 깨졌다).
        raw = orig(f)[off:off + mx]        # ⚠️«수정 중인 버퍼»가 아니라 **원본**에서 읽는다
        lead = 0
        while lead < len(raw) and raw[lead] < 0x20:
            lead += 1
        pre = raw[:lead]
        ko = kr[k]
        s = ''.join(chr(c) for c in pre)
        if s and ko.startswith(s):
            ko = ko[len(s):]                       # 번역문이 이미 갖고 있으면 중복 방지
        # ★구분자는 **원본 바이트를 그대로** 쓴다 — `0x0D` 인 항목이 817개,
        #   `0x0A` 인 항목이 63개다. 한쪽으로 몰아 쓰면 그 63개가 깨진다.
        seps = [x for x in raw if x in (0x0A, 0x0D)]
        parts = ko.split('|')
        # ★고정폭 UI — 원문의 줄이 **전부 같은 바이트 길이**면 그건 «칸»이다.
        #   짧게 쓰고 NUL 로 채우면 그 줄부터 화면이 통째로 비어 버린다
        #   (전투 퇴각창 `退却します。/は い/いいえ` 가 빈 창이 됐다).
        #   ⇒ 전각 공백으로 원문 줄 길이까지 채운다.
        cell = None
        jp_lines = re.split(r'[\n\r]', raw[lead:].split(b'\x00')[0].decode('cp932', 'replace'))
        if len(jp_lines) == len(parts) > 1:
            w = {len(x.encode('cp932', 'replace')) for x in jp_lines}
            if len(w) == 1 and w.pop() % 2 == 0:
                cell = len(jp_lines[0].encode('cp932', 'replace'))
        bb = bytearray(pre)
        for n, s in enumerate(parts):
            if n:
                bb.append(seps[n - 1] if n - 1 < len(seps) else 0x0D)
            e = C.encode_sjis(s, cmap)
            if cell and len(e) < cell:
                # ★★«정확히» 원문 줄 길이까지 채운다 — 1 B 라도 모자라면
                #   렌더러가 **줄바꿈 바이트(0x0A)까지 글자로 읽어** 줄 끝에
                #   쓰레기 글자가 찍힌다 (2026-08-24 실기: 「진군시킨다.」 뒤 「를」).
                #   ⛔예전엔 `(부족분)//2` 라 **홀수 부족분이 그대로 남았다**.
                pad = cell - len(e)
                e += b' ' * (pad % 2) + '　'.encode('cp932') * (pad // 2)
            bb += e
        b = bytes(bb)
        if len(b) > mx:
            over.append((k, len(b), mx)); continue
        # ★★남는 자리를 **NUL 로 채우지 않는다** (2026-08-23 실기)
        #   원문이 `max` 를 정확히 꽉 채우는 대사가 많다(종단자는 그 «뒤»에 있다).
        #   거기에 NUL 을 박으면 대사창이 떴다가 **바로 닫힌다** — 회견 화면에서
        #   「의견이 안 나온다」로 보였다. NUL 패딩이 0 인 대사만 멀쩡했다.
        #   ⇒ 원본 종단자 자리(`t`)까지는 **전각 공백**으로 채우고,
        #     그 뒤는 **원본 바이트를 그대로** 돌려 놓는다.
        t = mx
        for i in range(mx):
            if raw[i] in (0x00, 0x15):
                t = i; break
        if len(b) <= t:
            pad = t - len(b)
            b = b + (b'\x20' if pad % 2 else b'') + '　'.encode('cp932') * (pad // 2)
            b = b + raw[t:]
        else:
            b = b + bytes(mx - len(b))
        d = get(f)
        d[off:off + mx] = b[:mx]
        stat['실행파일'] += 1


    # ── ★`BTL_MAIN.BIN` 의 «반각 필드» (기술·마법명 / 병종명)
    #    반각 1바이트로 저장되고 화면엔 전각으로 그려진다 -> `tools/halfwidth.py`
    #    · 기술·마법명 60개 = 영문판 ASCII 이식(코드 63개로는 한글이 안 들어간다)
    #    · 병종명 21종×2 = 한글(구 5 칸에 글리프)
    import halfwidth as H
    hm = H.load()
    import tr_job
    ea = os.path.join(ROOT, 'work', 'en_ascii.json')
    if os.path.exists(ea):
        d = get('/BTL_MAIN.BIN')
        for r in json.load(io.open(ea, encoding='utf-8')):
            b = r['en'].encode('ascii')
            if len(b) > r['cap']:
                over.append(('BTL기술 ' + r['ja'], len(b), r['cap'])); continue
            d[r['off']:r['off'] + r['cap']] = b + bytes(r['cap'] - len(b))
            stat['기술명'] += 1
    if hm:
        # ★★반각 글자는 `SATURN.F12` 가 아니라 **`/0.BIN` 안의 8×8 폰트**로 그린다
        #    (VDP1 스프라이트를 렌더해 픽셀을 떠서 ISO 전수 검색으로 찾았다).
        import font8
        z = get('/0.BIN')
        stat['8x8폰트'] = font8.apply(z, hm)
        # ★대사 이름표는 `/0.BIN@17060` 의 «반각 주인공 7명» 목록을 그린다.
        for i, ko in enumerate(H.hero_names()):
            b = H.encode(ko[:H.HERO_LEN], hm)
            if b is None or not ko:
                continue
            o = H.HERO_OFF + i * H.HERO_STRIDE
            # ⚠️`HERO_LEN`(6) 까지만 쓴다 — 칸 간격은 8 이지만 뒤 2 B 는 종단자다.
            z[o:o + H.HERO_LEN] = b[:H.HERO_LEN] + b' ' * (H.HERO_LEN - len(b[:H.HERO_LEN]))
            stat['이름표'] += 1
        d = get('/BTL_MAIN.BIN')
        # ⚠️BTL 목록은 `HEISYU.BIN` 과 **역순**이다: BTL[k] <-> HEISYU[(20-k)*2]
        for start, stride, ln in ((119496, 8, 5), (119664, 12, 8)):
            for k in range(21):
                ko = tr_job.HEISYU.get((20 - k) * 2, '')
                if not ko:
                    continue
                b = H.encode(ko[:ln], hm)
                if b is None:
                    over.append(('BTL병종 ' + ko, 0, ln)); continue
                o = start + k * stride
                d[o:o + ln] = b[:ln] + b' ' * (ln - len(b[:ln]))
                stat['병종명'] += 1

    if '/JOB.BIN' in buf:                                    # ★성장률 블록은 원본 그대로여야 한다
        j, o = buf['/JOB.BIN'], orig('/JOB.BIN')
        bad = [g for g in range(len(o) // 192) if j[g * 192 + 0xB4:g * 192 + 0xC0] != o[g * 192 + 0xB4:g * 192 + 0xC0]]
        assert not bad, ('⛔ JOB.BIN 성장률 블록이 바뀜', bad)
    for f, d in buf.items():
        open(os.path.join(OUT, f.lstrip('/')), 'wb').write(bytes(d))
    print('되넣기: %s' % ', '.join('%s %d' % (k, v) for k, v in sorted(stat.items())))
    print('바뀐 파일 %d개 -> work/build/' % len(buf))
    if over:
        print('\n★예산 초과로 «건너뛴» %d행' % len(over))
        for x in over[:10]:
            print('   %-26s %d > %d B' % x)


if __name__ == '__main__':
    main()
