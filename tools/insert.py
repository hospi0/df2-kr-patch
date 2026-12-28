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
import io, struct, json, os, re, sys, collections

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



def strip_indent(ko):
    """★12-22 하스피 «전부 들여쓰기 지우고» — 줄마다 맨 앞 공백(전각·반각) 삭제.
    단 줄 안쪽에도 전각 공백·연속 공백이 있으면 칸 맞춤(「　　예　　　　아니오」「 돌 격  」「　１년　１월」)이라 그대로."""
    lines = ko.split('|')
    if any(re.search(r'　|  ', re.sub(r'^[　 ]+', '', l).rstrip('　 ')) for l in lines):
        return ko                                  # 줄 안쪽에도 전각·연속 공백 = 칸 맞춤
    if not re.search(r'[가-힣]', ko):
        return ko
    def keep(l):
        # ★12-22 하스피(일대일대결 메뉴 커서가 글자를 덮음): 「　 예」= 커서 자리(전각+반각) → 지우지 않는다
        #   ⛔«앞뒤 공백 = 가운데 맞춤» 규칙은 넣었다가 뺐다 — 「　%s사단이 … 공격합니다! 」(끝 공백) 들여쓰기가 살아남(12-22 «앞에 띄어쓰기 다 뺐다며?»).
        #     전투 명령 칸은 하스피 «왼쪽 정렬» 로 번역 자체를 왼쪽 붙임(칸 뒤 공백 채움).
        return l.startswith('　 ')
    return '|'.join(l if keep(l) else re.sub(r'^[　 ]+', '', l) for l in lines)

def addr_tail(d, off):
    """off 가 «램 주소 워드의 중간»이면 다음 4정렬 경계까지 남은 바이트 수, 아니면 0"""
    if off % 4 == 0:
        return 0
    v = struct.unpack_from('>I', d, off & ~3)[0]
    return 4 - off % 4 if 0x06000000 <= v < 0x06100000 or 0x00200000 <= v < 0x00300000 else 0


EXE_WIN_PX, EXE_WIN_LINES = 216, 3


def exe_wrap(ko, is_dialog):
    """★12-22 실행 파일 대사창(원래 끝 15 00) — 낱말 경계 줄바꿈. 공백 → '|'(=0x0D) 라 바이트 수 불변.
    창 = 216px(전각 12·반각 6) × 3줄. `%s` 는 이름 최대 6자(72px), `%d` 류는 18px 로 잡는다."""
    if not is_dialog or '|' in ko:
        return ko
    def px(t):
        t2 = re.sub(r'%(?:\d+)?l?[sdxX]', lambda m: '\x01' if m.group().endswith('s') else '\x02', t)
        return sum(72 if c == '\x01' else 18 if c == '\x02' else 6 if c.isascii() else 12 for c in t2)
    if px(ko) <= EXE_WIN_PX:
        return ko
    lines, cur = [], ''
    for w in ko.split(' '):
        cand = (cur + ' ' + w) if cur else w
        if px(cand) <= EXE_WIN_PX or not cur:
            cur = cand
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    if len(lines) > EXE_WIN_LINES or any(px(l) > EXE_WIN_PX for l in lines):
        return ko
    return '|'.join(lines)


PACK_ALL = ('/TA_MAIN.BIN', '/NAI_MAIN.BIN', '/SPE_MAIN.BIN')   # 이 파일들은 훅 자리 때문에 모든 묶음을 다시 채운다
EXE_BASE = {'/0.BIN': 0x06010000, '/TA_MAIN.BIN': 0x06060000, '/NAI_MAIN.BIN': 0x06060000,
            '/SPE_MAIN.BIN': 0x06060000, '/BTL_MAIN.BIN': 0x06060000}


def pc_literals(d, base, target):
    """target 을 담은 4바이트 리터럴 중 «PC 상대 MOV.L 이 실제로 읽는» 자리 목록"""
    out = []
    pat = struct.pack('>I', target)
    i = d.find(pat)
    while i >= 0:
        if i % 4 == 0:
            for ins in range(max(0, i - 1020), i, 2):          # MOV.L @(disp,PC),Rn = Dndd
                w = (d[ins] << 8) | d[ins + 1]
                if (w & 0xF000) == 0xD000 and ((ins + 4) & ~3) + (w & 0xFF) * 4 == i:
                    out.append(i); break
        i = d.find(pat, i + 1)
    return out


def str_refs(d, base, target):
    """target(문자열 시작)을 가리키는 자리 = PC 상대 리터럴 + 포인터 표 칸.
    -> (자리 목록, 정체불명 있음?)  정체불명이 하나라도 있으면 옮기지 않는다."""
    pcs = set(pc_literals(d, base, target))
    lo, hi = base, base + len(d)
    pat = struct.pack('>I', target); out, unknown = [], False
    i = d.find(pat)
    while i >= 0:
        if i % 4 == 0:
            nb = [struct.unpack_from('>I', d, j)[0] for j in (i - 8, i - 4, i + 4, i + 8) if 0 <= j <= len(d) - 4]
            if i in pcs or any(lo <= v < hi for v in nb):
                out.append(i)
            else:
                unknown = True
        i = d.find(pat, i + 1)
    return out, unknown


def relocate_exe(get, orig, kr, WROTE, cmap, stat, over):
    """★실행 파일 문자열 «묶음 다시 채우기» (2026-12-22)

    같은 파일에서 «연달아 붙은» 번역 문자열 묶음을 빈틈 없이 다시 채워, 한글이 짧아 생긴 자리를
    묶음 끝으로 모은다 → 띄어쓰기 되살린 문장(예산만 넘치던 것)이 들어간다.
    묶음에 넣는 조건(하나라도 안 맞으면 거기서 묶음을 끊는다):
      · 시작을 가리키는 참조가 «PC 상대 리터럴·포인터 표 칸»으로만 확인되고 정체불명 참조 0
      · 문자열 중간을 가리키는 참조 0 (꼬리 공유 문자열 제외)
      · 칸 고정 UI 아님 · 원래 끝이 «15 00»(대사) 또는 «00»(C 문자열)
    원래 4바이트 정렬이던 문자열은 새 자리도 4바이트 정렬. 묶음 밖 바이트는 하나도 안 건드린다.
    """
    import merge_tr as M
    sp_p = os.path.join(ROOT, 'work', 'space_restore.json')
    SP = json.load(io.open(sp_p, encoding='utf-8')) if os.path.exists(sp_p) else {}
    cor = M.corpus()
    want = {}
    for k, r in SP.items():
        if k not in WROTE or kr.get(k) == r or k not in cor:
            continue
        ja, budget, mode = cor[k]
        bad = M.check(k, ja, r, budget, mode)
        if bad and all(x.startswith('예산') for x in bad) and not M.ui_too_wide(k, ja, r):
            want[k] = r
    _ko = os.path.join(ROOT, 'work', 'kr_over.json')
    KR_OVER2 = json.load(io.open(_ko, encoding='utf-8')) if os.path.exists(_ko) else {}
    for k, r in KR_OVER2.items():
        if k in WROTE:
            assert not M.ui_too_wide(k, cor[k][0], r), ('⛔긴 번역이 메뉴·칸 폭을 넘음', k, r)
            want[k] = r
    if not want:
        return 0
    n_moved = 0; done = set(); PACK = []
    files = sorted({WROTE[k][0] for k in want})
    for f in files:
        B = EXE_BASE[f]; o = orig(f); d = get(f)
        allref = collections.Counter(struct.unpack_from('>I', o, i)[0] for i in range(0, len(o) - 3, 4))
        ents = []
        for k, (ef, off, mx, clen, t, cell) in WROTE.items():
            if ef != f:
                continue
            if t <= mx and o[off + t] == 0x15 and o[off + t + 1] == 0:
                tail = b'\x15\x00'
            elif t <= mx and o[off + t] == 0x00:
                tail = b'\x00'
            else:
                ents.append((off, None, k)); continue
            end = off + t + len(tail)
            refs, unk = str_refs(o, B, B + off)
            ok = (not cell) and refs and not unk and not any(allref.get(B + off + x) for x in range(1, end - off))
            ents.append((off, (end, refs, tail, mx, t) if ok else None, k))
        ents.sort()
        # 묶음: 조건 맞는 문자열이 «채움(00·09)만 사이에 두고» 이어진 구간
        runs, cur = [], []
        for i, (off, info, k) in enumerate(ents):
            if info is None:
                if cur: runs.append(cur); cur = []
                continue
            if cur:
                pend = cur[-1][1][0]
                if not (pend <= off and all(x in (0, 9) for x in o[pend:off])):
                    runs.append(cur); cur = []
            cur.append((off, info, k))
        if cur: runs.append(cur)
        for run in runs:
            if f not in PACK_ALL and not any(k in want for _, _, k in run):
                continue
            start = run[0][0]
            # 묶음 끝 = 마지막 문자열 끝 + 뒤따르는 채움(00) — 다음 바이트가 09 면 그 앞까지
            stop = run[-1][1][0]
            def build(use):
                blobs = []
                for off, (end, refs, tail, mx, t), k in run:
                    if k in KR_OVER2 and k not in use:          # 못 넣으면 원문 바이트 그대로
                        blobs.append((off, bytes(o[off:end]), refs, off % 4 == 0, k)); continue
                    txt = want[k] if k in use else kr[k]
                    raw = o[off:off + mx + 4]
                    lead = 0
                    while lead < len(raw) and raw[lead] < 0x20:
                        lead += 1
                    s0 = ''.join(chr(c) for c in raw[:lead])
                    ko = txt[len(s0):] if s0 and txt.startswith(s0) else txt
                    if k in UI_NUL_G and '|' not in ko:
                        ko = ko.rstrip(' ')
                    seps = [x for x in raw[:t] if x in (0x0A, 0x0D)]
                    ko = strip_indent(ko)
                    ko = JH.conv(ko)
                    if k in JH.DIV_IDS:
                        assert ko == '%s사단', ko
                        ko = '%s' + JH.DIV_CH
                    ko = exe_wrap(ko, tail == b'\x15\x00')
                    body = bytearray(raw[:lead])
                    for i, part in enumerate(ko.split('|')):
                        if i:
                            body.append(seps[i - 1] if i - 1 < len(seps) else 0x0D)
                        body += C.encode_sjis(part, CMAPX)
                    blobs.append((off, bytes(body) + tail, refs, off % 4 == 0, k))
                pos = start; place = []
                for off, blob, refs, al, k in blobs:
                    if al and pos % 4:
                        pos += 4 - pos % 4
                    place.append((pos, off, blob, refs, k)); pos += len(blob)
                return pos, place
            use = [k for _, _, k in run if k in want]
            pos, place = build(set(use))
            while pos > stop and use:                       # 모자라면 «들어가는 만큼만» 띄어쓰기 문장
                drop = use.pop()
                over.append((drop + ' 묶음 자리 부족(띄어쓰기 못 넣음)', 0, 0))
                pos, place = build(set(use))
            if pos > stop:
                continue
            PACK.append(dict(file=f, start=start, stop=stop,
                             place=[[p, off, blob.hex(), refs, k] for p, off, blob, refs, k in place]))
            region = bytearray(stop - start)
            for p, off, blob, refs, k in place:
                region[p - start:p - start + len(blob)] = blob
            d[start:stop] = region
            for p, off, blob, refs, k in place:
                for L in refs:
                    d[L:L + 4] = struct.pack('>I', B + p)
                if k in use:
                    n_moved += 1
                    done.add(k)
        stat['묶음 ' + f] = sum(1 for r in runs if any(k in want for _, _, k in r))
    for k in sorted(set(want) - done):
        if not any(x[0].startswith(k + ' ') for x in over):
            over.append((k + (' ⛔긴 번역 못 넣음 → 원문 그대로' if k in KR_OVER2 else ' 띄어쓰기 못 넣음(참조 미확인·묶음 밖)'), 0, 0))
    stat['띄어쓰기 원함'] = len(want)
    json.dump(PACK, open(os.path.join(OUT, 'exe_pack.json'), 'w'))       # 검산용(tools/verify_exe_pack.py)
    return n_moved


import josa_hook as JH
import sh2asm as _SA
sh2asm_assemble = _SA.assemble
CMAPX = None


def main():
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    cmap = C.load()
    global CMAPX
    MK = JH.marks()
    json.dump(MK, io.open(os.path.join(ROOT, 'work', 'josa_marks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    CMAPX = dict(cmap); CMAPX.update(MK)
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

    # ── `.EVE` ★2026-12-22 «파일 다시 짜기» — 문장 길이 자유, 주소는 tools/eve_ptr.py 가 다시 계산
    #   · 낱말 경계 줄 나누기 + 3줄 넘으면 쪽 나누기(tools/eve_layout.py). ⛔문장을 줄이지 않는다.
    #   · 쪽 나누기 = 본문 사이에 «15 00 + 같은 화자 명령(84 10 rec 00 00) + 85»를 끼운다
    #     (원문 대사 사이 구조 그대로). 화자 명령 뒤 대사가 아니면 쪽을 나누지 않는다.
    #   · 파일 크기 상한 = 영문판 크기(영문판이 이미 그 크기로 돌아간다).
    import eve_ptr as EP, eve_layout as EL
    over = []
    # ★★12-22 주소 = «해석기 역어셈블로 밝힌 명령 형식으로 걸어서 얻은 것»만(tools/eve_walk.py).
    #   ⛔eve_ptr.json(영문판 대조 + 명령 모양 짐작)은 가짜 주소(FIELD001@291 = `29 10` 비교 명령)로
    #   1~3차 시험판 크래시를 냈다. 쓰지 말 것.
    _W = json.load(io.open(os.path.join(ROOT, 'work', 'eve_walk.json'), encoding='utf-8'))
    PTR = {f: v['ptrs'] for f, v in _W.items()}
    REAL = {f: {a for a, b, c in v['texts']} for f, v in _W.items()}     # 걷기로 확인된 진짜 문자열 시작
    byfile = collections.defaultdict(list)
    PAGES = {}
    for r in load('eve_text.json'):
        k = '%s#%d' % (r['file'], r['idx'])
        # ⛔⛔12-22 «제어 코드(<0D> 말고) 2개 이상» = 대사가 아니라 바이트코드를 잘못 뽑은 것
        #   (`<1A><11><10>見` = 변수 0x50 읽기 명령). 번역해 쓰면 변수 번호가 바뀌어
        #   진행이 꼬이고 크래시(FIELD_01 마을 «오류 777»). 원본 바이트 그대로 둔다.
        if len([c for c in CTRL.findall(r['ja']) if c != '0D']) >= 2:
            stat['EVE가짜문자열건너뜀'] += 1
            continue
        if r['off'] not in REAL[r['file']]:
            stat['EVE걷기밖문자열건너뜀'] += 1          # 바이트코드를 문자열로 잘못 뽑은 것
            continue
        if k in kr:
            byfile[r['file']].append((r, kr[k]))
    for f, rows in sorted(byfile.items()):
        j = orig(f)
        bodies = {}
        for r, ko in rows:
            a0, b0 = r['off'], r['off'] + r['len']
            spk = j[a0 - 6:a0] if ((j[a0 - 6:a0 - 4] == b'\x84\x10' and j[a0 - 1] == 0x85) or
                                   (j[a0 - 6:a0 - 4] == b'\xbd\x10' and j[a0 - 1] == 0xBE)) else None
            pg = EL.pages(ko)
            if len(pg) > 1 and spk is None:
                over.append(('%s#%d' % (f, r['idx']), '쪽 나눌 수 없는 대사가 3줄 넘음', len(pg))); pg = ['<0D>'.join(pg)]
            nb = (b'\x15\x00' + spk).join(enc_eve(x, cmap, ra, rb) for x in pg) if len(pg) > 1 \
                else enc_eve(pg[0], cmap, ra, rb)
            bodies[a0] = (b0, nb)
            PAGES.setdefault(f, {})[a0] = len(pg)
            stat['EVE'] += 1
            stat['EVE쪽나눔'] += len(pg) > 1
        nd = EP.rebuild(j, PTR[f], bodies)
        en = os.path.getsize(os.path.join(ROOT, 'work', 'en', f.lstrip('/')))
        assert len(nd) <= en, ('⛔%s 가 영문판보다 큼 %d > %d' % (f, len(nd), en))
        assert len(nd) < 0x10000
        # ★원본 크기 이하면 뒤를 0 으로 채워 «같은 크기» — ISO 디렉터리·배치를 안 건드린다.
        #   (넘으면 relocate_iso 로 자리를 늘려야 한다 — 2026-12-22 현재 40개 전부 원본 이하)
        assert len(nd) <= len(j), ('⛔%s 가 원본보다 커짐 %d > %d — ISO 재배치 필요' % (f, len(nd), len(j)))
        nd = nd + bytes(len(j) - len(nd))
        buf[f] = bytearray(nd)
        stat['EVE파일'] += 1
    json.dump(PAGES, open(os.path.join(OUT, 'eve_pages.json'), 'w'))   # 검산용(tools/verify_eve_walk.py)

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
            if k in KR_OVER:
                # ★제자리는 원본 그대로 두고(옮기기 단계가 묶음에 넣는다) 자리 정보만 남긴다
                _t = next((i for i in range(mx) if raw[i] in (0x00, 0x15)), mx)
                WROTE[k] = (f, off, mx, _t, _t, cell)
                continue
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

    UI_NUL = {'%s@%d' % (r['file'], r['off']) for r in load('exe_text.json') if r.get('kind') == 'nul'}
    WROTE = {}
    _ko = os.path.join(ROOT, 'work', 'kr_over.json')
    KR_OVER = json.load(io.open(_ko, encoding='utf-8')) if os.path.exists(_ko) else {}
    for k, (f, off, mx) in sorted(slot.items(), key=lambda x: (x[1][0], x[1][1])):
        # ★원문 «맨 앞의 제어 바이트»는 문자열의 일부다(국가명은 0x01~0x08 로 시작).
        #   번역문이 빠뜨리면 그 바이트가 지워져 **첫 글자가 통째로 밀린다**
        #   (실기에서 「하이랜드 왕국」 첫 글자가 깨졌다).
        raw = orig(f)[off:off + mx]        # ⚠️«수정 중인 버퍼»가 아니라 **원본**에서 읽는다
        lead = 0
        while lead < len(raw) and raw[lead] < 0x20:
            lead += 1
        # ★12-28 하스피 실기 크래시(내정 → 성 정보): 추출기가 문자열 앞 «함수 주소의 끝 바이트 0x20»을 공백 글자로 오인한 자리
        #   (NAI@31471 = 06061720 의 20). 들여쓰기 삭제가 그 바이트를 지워 글자가 한 칸 당겨지고 주소가 06061789 로 깨졌다.
        #   ⇒ 4정렬이 아닌 자리에서 시작하고 그 워드가 램 주소면, 다음 경계까지는 원본 바이트를 그대로 둔다.
        tail = addr_tail(orig(f), off)
        lead = max(lead, tail)
        pre = raw[:lead]
        ko = kr[k]
        if k in UI_NUL and '|' not in ko:
            ko = ko.rstrip(' ')          # ★12-22 UI 이름 끝 공백(`젤드키아 제국 `)은 %s 로 끼면 보인다
        s = ''.join(chr(c) for c in pre)
        if s and ko.startswith(s):
            ko = ko[len(s):]                       # 번역문이 이미 갖고 있으면 중복 방지
        # ★구분자는 **원본 바이트를 그대로** 쓴다 — `0x0D` 인 항목이 817개,
        #   `0x0A` 인 항목이 63개다. 한쪽으로 몰아 쓰면 그 63개가 깨진다.
        seps = [x for x in raw if x in (0x0A, 0x0D)]
        _t0 = next((i for i in range(len(raw) - 1) if raw[i] in (0x00, 0x15)), None)
        _t0 = _t0 if _t0 is not None else mx
        _dlg = orig(f)[off + _t0:off + _t0 + 2] == b'\x15\x00'
        ko = strip_indent(ko)
        ko = JH.conv(ko)                                 # ★12-22 %s 뒤 조사 → 자리표시
        if k in JH.DIV_IDS:                              # ★사단 목록: 이름 4자 이상이면 앞 3자 + 사단(훅이 처리)
            assert ko == '%s사단', ko
            ko = '%s' + JH.DIV_CH
        _ko2 = exe_wrap(ko, _dlg)
        if _ko2 != ko:
            stat['대사창 낱말줄바꿈'] += 1
        ko = _ko2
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
            e = C.encode_sjis(s, CMAPX)
            if cell and len(e) < cell:
                # ★★«정확히» 원문 줄 길이까지 채운다 — 1 B 라도 모자라면
                #   렌더러가 **줄바꿈 바이트(0x0A)까지 글자로 읽어** 줄 끝에
                #   쓰레기 글자가 찍힌다 (2026-08-24 실기: 「진군시킨다.」 뒤 「를」).
                #   ⛔예전엔 `(부족분)//2` 라 **홀수 부족분이 그대로 남았다**.
                pad = cell - len(e)
                e += b' ' * (pad % 2) + '　'.encode('cp932') * (pad // 2)
            bb += e
        b = bytes(bb)
        b_content = b
        if len(b) > mx:
            if k in KR_OVER:
                # ★제자리는 원본 그대로 두고(옮기기 단계가 묶음에 넣는다) 자리 정보만 남긴다
                _t = next((i for i in range(mx) if raw[i] in (0x00, 0x15)), mx)
                WROTE[k] = (f, off, mx, _t, _t, cell)
                continue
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
        if len(b) <= t and k in UI_NUL and orig(f)[off + t:off + t + 1] == b'\x00' and '|' not in ko:
            # ★★12-22 UI 글자(이름·메뉴, C 문자열 0x00 종단·한 줄)는 원본처럼 «0 으로» 채운다.
            #   전각 공백으로 채우면 `%s` 로 문장에 끼울 때 공백이 그대로 보였다
            #   (`　%s, 내정 시간입니다.` → `에벨스　　, 내정…`, TA_MAIN@0x7298).
            b = b + bytes(t - len(b)) + raw[t:]
            stat['UI0채움'] += 1
        elif len(b) <= t:
            pad = t - len(b)
            b = b + (b'\x20' if pad % 2 else b'') + '　'.encode('cp932') * (pad // 2)
            b = b + raw[t:]
        else:
            b = b + bytes(mx - len(b))
        d = get(f)
        d[off:off + mx] = b[:mx]
        stat['실행파일'] += 1
        WROTE[k] = (f, off, mx, len(b_content), t, cell)


    # ── ★★12-22 실행 파일 문자열 «옮기기» — 띄어쓰기 되살린 문장이 예산만 넘치면 같은 파일 안
    #    «한글이 짧아 남는 대사 자리»로 옮기고, 그 문자열을 읽는 PC 상대 리터럴만 새 주소로 고친다.
    #    파일 크기·램 배치 불변. 자리 대사는 «번역 + 원래 끝 15 00» 으로 먼저 닫는다(0 이 15 앞에 오면 창이 바로 닫힘).
    global UI_NUL_G
    UI_NUL_G = UI_NUL
    stat['옮김'] = relocate_exe(get, orig, kr, WROTE, cmap, stat, over)
    # ── ★12-22 조사 훅: TA·NAI·SPE 의 sprintf 리터럴 → 감싸기(묶음 끝 빈자리에 넣음)
    import halfwidth as _HW
    _hm = _HW.load()
    _P = json.load(open(os.path.join(OUT, 'exe_pack.json')))
    HOOK = {}
    # ★받침 목록 자리 = SATURN.F12 의 «배정 안 됐고 원문도 안 쓰는» 연속 한자 칸 4구간(LWRAM 0x00200000 + 파일 오프셋)
    _used = {v['idx'] for v in cmap.values()} | {v['idx'] for v in MK.values()}
    _fq = C.jp_kanji_freq(); _free = []
    for _i, _ku, _ten in C.slots():
        if _i in _used: continue
        try:
            if _fq.get(C.kuten_to_sjis(_ku, _ten).decode('cp932'), 0): continue
        except Exception: pass
        _free.append(_i)
    _free.sort(); _runs = []; _s = _p = _free[0]
    for _i in _free[1:]:
        if _i != _p + 1: _runs.append((_s, _p)); _s = _i
        _p = _i
    _runs.append((_s, _p))
    _runs = sorted(_runs, key=lambda r: -(r[1] - r[0]))[:4]
    JOSA_EXT = [(0x00200000 + 0x780 + a * 18, (b - a + 1) * 18 // 2) for a, b in _runs]
    JOSA_EXT_SLOTS = [(a, b) for a, b in _runs]
    for f in JH.HOOK_FILES:
        free = []
        for r in _P:
            if r['file'] != f: continue
            last = max(p + len(bytes.fromhex(b)) for p, o_, b, refs, k in r['place'])
            free.append((last, r['stop']))
        HOOK[f] = JH.install(get(f), EXE_BASE[f], free, cmap, _hm, MK, ext_lists=JOSA_EXT, with_div=any(i.startswith(f + '@') for i in JH.DIV_IDS))
        stat['조사훅 sprintf ' + f] = len(HOOK[f]['lits'])
    json.dump(HOOK, open(os.path.join(OUT, 'josa_hook.json'), 'w'))
    # ── ★12-22 작은 8×8 이름표 훅(tools/name8_hook.py): 조사 훅이 쓰고 남은 묶음 끝 자리에 넣는다
    import name8_hook as N8, tr_names as _TN, tr_job as _TJ
    def _left(f):
        fr = []
        for r in _P:
            if r['file'] != f: continue
            last = max(p + len(bytes.fromhex(b)) for p, o_, b, refs, k in r['place'])
            fr.append([last, r['stop']])
        for a, b in HOOK.get(f, {}).get('regions', []):
            nf = []
            for x, y in fr:
                if b <= x or a >= y: nf.append([x, y])
                else:
                    if x < a: nf.append([x, a])
                    if b < y: nf.append([b, y])
            fr = nf
        return fr
    _ch = {c for v in list(_TN.NAMES.values()) + list(_TJ.HEISYU.values()) for c in (v or '') if '가' <= c <= '힣'}
    _ch = {c for c in _ch if c not in _hm and c in cmap}
    _tab, _n8 = N8.table(_ch, cmap)
    N8REC = {'n': _n8, 'sites': []}
    for f, litoff, preg in N8.SITES:
        dd = get(f)
        assert struct.unpack_from('>I', orig(f), litoff)[0] == N8.BLIT, ('8x8 그리기 리터럴 자리 다름', f, hex(litoff))
        fr = sorted(_left(f), key=lambda x: -(x[1] - x[0]))
        code = sh2asm_assemble(N8.asm(preg, _n8), 0)
        a = (fr[0][0] + 3) & ~3
        assert fr[0][1] - a >= len(code), ('8x8 훅 자리 없음', f)
        blob = sh2asm_assemble(N8.asm(preg, _n8), EXE_BASE[f] + a)
        dd[a:a + len(blob)] = blob
        dd[litoff:litoff + 4] = struct.pack('>I', EXE_BASE[f] + a)
        HOOK.setdefault(f, {'regions': [], 'lits': [], 'code': 0}).setdefault('regions', []).append([a, a + len(blob)])
        N8REC['sites'].append([f, litoff, a, len(blob), EXE_BASE[f] + a])
    json.dump(HOOK, open(os.path.join(OUT, 'josa_hook.json'), 'w'))
    json.dump(N8REC, open(os.path.join(OUT, 'name8_hook.json'), 'w'))
    stat['8x8 이름 글자'] = _n8
    # ── ★12-22 목록 글자 그리기(사단·성 목록 등): 가타카나(0x8340~96)를 «2구 칸의 반각 가타카나 그림»으로
    #    6px 에 그리던 판정 상수(0x7CC0)를 0 으로 → 가나 칸에 넣은 한글도 전각 12px 로 그린다.
    #    (원본 2구 칸엔 반각 가타카나 모양이 그려져 있어 «에벨스»가 «ｿﾙｨ»로 찍혔다)
    CODEPATCH = []
    for f, off in (('/TA_MAIN.BIN', 0xE90C), ('/NAI_MAIN.BIN', 0x6CEC), ('/SPE_MAIN.BIN', 0x3F1C)):
        dd = get(f)
        assert bytes(orig(f)[off:off + 6]) == bytes.fromhex('7cc0fe5efe5f'), ('반각 판정 상수 자리 다름', f)
        dd[off:off + 2] = b'\x00\x00'
        CODEPATCH.append([f, off, 2])
    json.dump(CODEPATCH, open(os.path.join(OUT, 'code_patch.json'), 'w'))
    stat['목록 가나 전각화'] = len(CODEPATCH)
    # 글꼴: 표식 칸에 «받침 없음» 조사 그리기 (work/build/SATURN.F12 바탕)
    import font as _F, bdf as _bdf
    _fd = bytearray(open(os.path.join(ROOT, 'work', 'build', 'SATURN.F12'), 'rb').read())
    _g, _meta = _bdf.load(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri11.bdf')
    for ch, e in MK.items():
        src_idx = cmap[e['glyph']]['idx']
        _fd[0x780 + e['idx'] * 18:0x780 + e['idx'] * 18 + 18] = _fd[0x780 + src_idx * 18:0x780 + src_idx * 18 + 18]
    _fd[N8.F12_OFF:N8.F12_OFF + N8.F12_LEN] = _tab                # ★2구 칸 = 8×8 이름 그림 표
    _ext = {}
    for f in JH.HOOK_FILES:
        for a, h in HOOK[f].get('ext', {}).items():
            a = int(a); assert _ext.get(a, h) == h, '세 파일 받침 목록이 다름'; _ext[a] = h
    for a, h in _ext.items():                                         # ★받침 목록 = 빈 한자 칸
        o_ = a - 0x00200000; _fd[o_:o_ + len(h) // 2] = bytes.fromhex(h)
        assert all(0x780 + x * 18 <= o_ and o_ + len(h) // 2 <= 0x780 + (y + 1) * 18 for x, y in [next(r for r in JOSA_EXT_SLOTS if 0x780 + r[0] * 18 <= o_ < 0x780 + (r[1] + 1) * 18)]), '받침 목록이 빈 칸 밖'
    open(os.path.join(OUT, 'SATURN.F12'), 'wb').write(bytes(_fd))
    json.dump({k: [v[0], v[1], v[4]] for k, v in WROTE.items()}, open(os.path.join(OUT, 'exe_wrote.json'), 'w'))

    # ── ★`BTL_MAIN.BIN` 의 «반각 필드» (기술·마법명 / 병종명)
    #    반각 1바이트로 저장되고 화면엔 전각으로 그려진다 -> `tools/halfwidth.py`
    #    · 기술·마법명 60개 = 영문판 ASCII 이식(코드 63개로는 한글이 안 들어간다)
    #    · 병종명 21종×2 = 한글(구 5 칸에 글리프)
    import halfwidth as H
    hm = H.load()
    import tr_job
    ea = os.path.join(ROOT, 'work', 'en_ascii.json')
    if os.path.exists(ea):
        # ★12-22 하스피 «기술명은» → 영문 이식 대신 한글(tools/tr_waza.py, 5자 이내 = 기술 목록 상자 폭).
        #   기술 이름·설명 = 포인터 표(0x24600~0x247AC) 하나로만 가리키는 «문자열 묶음»(0x8EB4~).
        #   ⇒ 묶음 전체를 다시 채운다: 이름 = 한글, 설명 = 이미 제자리에 쓴 한글(끝 00 까지).
        #      문자열마다 4바이트 정렬, 원래 앞에 09 가 있던 문자열은 새 자리 앞에도 09. 포인터만 고친다.
        import tr_waza
        f_ = '/BTL_MAIN.BIN'; d = get(f_); o = orig(f_); B = EXE_BASE[f_]
        names = {r['off']: r for r in json.load(io.open(ea, encoding='utf-8'))}
        tgt = sorted({struct.unpack_from('>I', o, i)[0] - B for i in range(0x245C8, 0x247B0, 4)   # 포인터 표 122칸(0x245C8~0x247AC)
                      if B + 0x8E00 <= struct.unpack_from('>I', o, i)[0] < B + 0xA000})
        assert set(names) <= set(tgt), '기술명이 포인터 표 밖'
        allref = collections.Counter(struct.unpack_from('>I', o, i)[0] for i in range(0, len(o) - 3, 4))
        start = tgt[0] - (1 if o[tgt[0] - 1] == 9 else 0)
        stop = o.index(0, tgt[-1]) + 1
        cover = bytearray(stop - start); items = []
        for S in tgt:
            Ew = o.index(0, S)
            refs, unk = str_refs(o, B, B + S)
            assert refs and not unk, ('묶음 문자열 참조 확인 안 됨', hex(S), unk)
            assert not any(allref.get(B + S + x) for x in range(1, Ew - S + 1)), ('문자열 중간 참조', hex(S))
            cover[S - start:Ew + 1 - start] = b'\1' * (Ew + 1 - S)
            if S in names:
                body = C.encode_sjis(tr_waza.WAZA[names[S]['ja']], CMAPX); k = 'WAZA ' + names[S]['ja']
            else:
                body = bytes(d[S:d.index(0, S)]); k = 'WAZA설명@%d' % S
                assert d.index(0, S) <= Ew, ('설명이 원래 칸을 넘음', hex(S))
            items.append((S, body, refs, o[S - 1] == 9, k))
        assert all(cover[i] or o[start + i] in (0, 9) for i in range(stop - start)), '묶음 안에 남의 바이트'
        pos = start; place = []
        for S, body, refs, pre9, k in items:
            p_ = pos + (1 if pre9 else 0)
            if not k.startswith('WAZA '):
                p_ += -p_ % 4            # 설명은 원래처럼 4정렬. 이름은 0.BIN strcpy(0x06036858, 바이트 단위)로만 읽혀 정렬 불필요
            place.append((p_, S, body + b'\0', refs, k, pre9)); pos = p_ + len(body) + 1
        assert pos <= stop, ('기술 묶음 자리 부족', pos - stop)
        region = bytearray(stop - start)
        for p_, S, blob, refs, k, pre9 in place:
            region[p_ - start:p_ - start + len(blob)] = blob
            if pre9: region[p_ - start - 1] = 9
        d[start:stop] = region
        for p_, S, blob, refs, k, pre9 in place:
            for L in refs:
                d[L:L + 4] = struct.pack('>I', B + p_)
        stat['기술명'] = len(names); stat['기술 묶음 남는 B'] = stop - pos
        _pp = os.path.join(OUT, 'exe_pack.json'); _PK = json.load(open(_pp))
        _PK.append(dict(file=f_, start=start, stop=stop,
                        place=[[p_, S, blob.hex(), refs, k] for p_, S, blob, refs, k, pre9 in place]))
        json.dump(_PK, open(_pp, 'w'))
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
            # ★12-22 남는 자리는 공백이 아니라 0(종단자) — 공백이면 «%s, 내정 시간입니다» 에
            #   이름 뒤 공백 3칸이 끼어 `에벨스      ,` 가 됐다(원본은 이름이 6칸을 채워 티가 안 났다).
            z[o:o + H.HERO_LEN] = b[:H.HERO_LEN] + bytes(H.HERO_LEN - len(b[:H.HERO_LEN]))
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
        for x in over:
            print('   %-26s %s > %s' % tuple(x))


if __name__ == '__main__':
    main()
