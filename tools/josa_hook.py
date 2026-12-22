# -*- coding: utf-8 -*-
"""★%s 뒤 조사 자동 선택 훅 (2026-12-22, 하스피 «조사훅 ㄱ»)

sprintf(0x06036734) 를 부르는 함수 중 «조사 표식 든 서식 문자열»을 쓰는 곳의 sprintf 리터럴만
감싸기 함수로 돌린다. 감싸기 = 원래 sprintf 호출 → 출력 버퍼를 훑어 조사 표식을 바로 앞 글자
받침에 맞는 조사로 바꾼다(2바이트 → 2바이트, 길이 불변).
  · ⛔스택을 건드리지 않고 sprintf 를 부른다(가변 인자가 스택에 있다) — PR·버퍼는 정적 칸에 저장.
  · 받침 판정 = 받침 있는 글자의 코드 목록(한자 칸 SJIS · 가나 칸 SJIS · 반각 1바이트)을 훑는다.
    ⛔한자 칸 배정은 바꾸지 않는다(첫 배포 뒤 글자 번호 고정 규칙).
  · 표식 = 빈 한자 칸 4개(을/를·이/가·은/는·과/와). 글꼴에는 «받침 없음» 쪽 조사를 그려 둔다.
"""
import os, sys, json, io, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm

SPRINTF = 0x06036734
PAIRS = [('을', '를'), ('이', '가'), ('은', '는'), ('과', '와')]   # (받침 있음, 받침 없음)


def has_b(c):
    return '가' <= c <= '힣' and (ord(c) - 0xAC00) % 28 != 0


def asm_text(save, desc, mark, mdiv=0):
    """SAVE: +0 PR, +4 버퍼, +8 반환값.  레지스터: r7=p r3=받침 r4=키 r5=표식표 r1·r2·r6 임시
    mdiv=0 이면 사단 표식 처리를 넣지 않는다(서식이 NAI 에만 있다)."""
    t = _asm_full(save, desc, mark, mdiv)
    if not mdiv:
        a = t.index('    mov.l  #0,r0\n    cmp/eq r0,r4\n    bt     div\n')
        t = t[:a] + t[a + len('    mov.l  #0,r0\n    cmp/eq r0,r4\n    bt     div\n'):]
        t = t[:t.index('div:\n')] + t[t.index('done:\n'):]
    return t


def _asm_full(save, desc, mark, mdiv):
    return f"""
wrap:
    mov.l  #{save},r0
    sts    pr,r1
    mov.l  r1,@r0
    mov.l  r4,@(4,r0)
    mov.l  #{SPRINTF},r0
    jsr    @r0
    nop
    mov.l  #{save},r1
    mov.l  r0,@(8,r1)
    mov.l  @(4,r1),r7
    mov    #0,r3
scan:
    mov.b  @r7+,r0
    extu.b r0,r0
    tst    r0,r0
    bt     done
    mov    r0,r4
    xor    #0x20,r0
    add    #-128,r0
    add    #-33,r0
    mov    #47,r1
    cmp/hs r1,r0
    bt     lookup
    mov.b  @r7+,r0
    extu.b r0,r0
    shll8  r4
    or     r0,r4
    mov.l  #{mdiv},r0
    cmp/eq r0,r4
    bt     div
    mov.l  #{mark},r5
    mov    #4,r6
mk:
    mov.w  @r5+,r0
    extu.w r0,r0
    cmp/eq r0,r4
    bt     ismark
    add    #4,r5
    dt     r6
    bf     mk
lookup:
    bsr    inlist
    nop
    mov    #0,r3
    bf     scan
    bra    scan
    mov    #1,r3
ismark:
    tst    r3,r3
    bf     useb1
    add    #2,r5
useb1:
    add    #-2,r7
    mov.b  @r5+,r0
    mov.b  r0,@r7
    add    #1,r7
    mov.b  @r5+,r0
    mov.b  r0,@r7
    add    #1,r7
    bra    scan
    mov    #0,r3
div:
    mov.l  #{save},r1
    mov.l  @(4,r1),r2
    mov    r7,r6
    add    #-2,r6
    mov    #3,r3
dl:
    tst    r3,r3
    bt     dput
    cmp/hs r6,r2
    bt     dput
    mov.b  @r2+,r0
    extu.b r0,r0
    xor    #0x20,r0
    add    #-128,r0
    add    #-33,r0
    mov    #47,r1
    cmp/hs r1,r0
    bt     dnext
    add    #1,r2
dnext:
    bra    dl
    add    #-1,r3
dput:
    mov.l  #{mark + 24},r5
    mov    #5,r3
dc:
    mov.b  @r5+,r0
    mov.b  r0,@r2
    add    #1,r2
    dt     r3
    bf     dc
    bra    done
    nop
done:
    mov.l  #{save},r1
    mov.l  @(8,r1),r0
    mov.l  @r1,r1
    jmp    @r1
    nop
inlist:
    mov.l  #{desc},r2
il1:
    mov.l  @r2+,r6
    tst    r6,r6
    bt     ilno
    mov.l  @r2+,r1
il2:
    mov.w  @r6+,r0
    extu.w r0,r0
    cmp/eq r0,r4
    bt     ilyes
    dt     r1
    bf     il2
    bra    il1
    nop
ilno:
    clrt
ilyes:
    rts
    nop
    .pool
"""


def build(code_at, data_at, extra_list_at, keys, marks, josa, mdiv=0, sadan=b'\0\0\0\0'):
    """code_at: 코드 자리(4정렬) / data_at: SAVE(8)+DESC(24)+MARK(24) 자리 / extra_list_at: [(주소, 칸수)] 목록 자리들
    keys: 받침 있는 코드(u16) 정렬 목록, marks: 표식 u16 4개, josa: [(있음 bytes2, 없음 bytes2)]*4
    -> {주소: bytes}"""
    save = data_at; desc = data_at + 12; mark = desc + 8 * (len(extra_list_at) + 1)
    # MARK 표: [표식 u16][받침 있음 2B][받침 없음 2B] (ismark: r10=있음 자리, 받침 없으면 +2)
    mk = b''.join(struct.pack('>H', m) + a + b for m, (a, b) in zip(marks, josa))
    # 목록 나누기
    out = {}
    lists, ki = [], 0
    for addr, cap in extra_list_at:
        part = keys[ki:ki + cap]; ki += len(part)
        out[addr] = b''.join(struct.pack('>H', k) for k in part)
        if part: lists.append((addr, len(part)))
    assert ki == len(keys), ('목록 자리 부족', len(keys), ki)
    d = b''.join(struct.pack('>II', a, n) for a, n in lists) + b'\0' * 8
    out[data_at] = b'\0' * 12 + d + b'\0' * (mark - desc - len(d)) + mk + sadan + b'\0'
    out[code_at] = sh2asm.assemble(asm_text(save, desc, mark, mdiv), code_at)
    return out


# ── 빌드 통합 ───────────────────────────────────────────────
MARK_CH = ['\ue000', '\ue001', '\ue002', '\ue003']        # 번역문 안 자리표시(빌드 때만)
DIV_CH = '\ue004'          # ★사단 목록 «%s사단» 표식 — 이름 4자 이상이면 앞 3자 + 사단(칸 64px)
DIV_IDS = {'/NAI_MAIN.BIN@19128'}
JOSA_OF = {'을': 0, '를': 0, '이': 1, '가': 1, '은': 2, '는': 2, '과': 3, '와': 3}
HOOK_FILES = ('/TA_MAIN.BIN', '/NAI_MAIN.BIN', '/SPE_MAIN.BIN')


def conv(ko):
    """`%s` 바로 뒤 조사 → 자리표시 (번역 파일은 그대로, 빌드 때만)"""
    import re as _re
    return _re.sub(r'(%(?:\d+)?l?s)([을를이가은는과와])', lambda m: m.group(1) + MARK_CH[JOSA_OF[m.group(2)]], ko)


def marks():
    """표식 칸 4개 = 원문이 안 쓰는 빈 한자 칸(배정에 없는 것) -> {자리표시: {'sjis','idx','glyph'}}"""
    import charmap as C
    cm = C.load()
    used = {v['idx'] for v in cm.values()}
    freq = C.jp_kanji_freq()
    out = {}
    for i, ku, ten in C.slots():
        if i in used:
            continue
        ch = C.kuten_to_sjis(ku, ten)
        try:
            if freq.get(ch.decode('cp932'), 0):
                continue
        except Exception:
            pass
        k = (MARK_CH + [DIV_CH])[len(out)]
        out[k] = {'sjis': ch.hex().upper(), 'idx': i, 'glyph': PAIRS[len(out)][1] if len(out) < 4 else '단'}
        if len(out) == 5:
            break
    return out


def batchim_keys(cmap, hm):
    """받침 있는 «이름 끝 글자»의 코드 목록 (한자 칸 SJIS · 가나 칸 SJIS · 반각 1바이트)"""
    import tr_names, tr_castle, tr_job, tr_magic, tr_item
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    srcs = list(tr_names.NAMES.values()) + list(tr_castle.CASTLES.values())
    for mod, attrs in ((tr_job, ('HEISYU', 'JOB')), (tr_magic, ('NAMES',)), (tr_item, ('NAMES',))):
        for a in attrs:
            srcs += list(getattr(mod, a, {}).values())
    srcs += [v for k, v in kr.items() if len(v or '') <= 12 and '|' not in (v or '')]
    last = {s.strip(' 　')[-1] for s in srcs if s and s.strip(' 　')}
    keys = set()
    for c in last:
        if not has_b(c):
            continue
        if c in cmap:
            keys.add(int(cmap[c]['sjis'], 16))
        if c in hm:
            keys.add(int(hm[c]['sjis'], 16)); keys.add(hm[c]['code'])
    return sorted(keys)


def install(d, base, free, cmap, hm, mk, ext_lists=None, with_div=False):
    """d(파일 bytearray)에 훅을 넣는다. free = [(시작, 끝)] 파일 오프셋 빈자리(묶음 끝).
    -> 기록(dict): 넣은 구역·바꾼 sprintf 리터럴"""
    import insert as _I
    keys = batchim_keys(cmap, hm)
    josa = [(bytes.fromhex(cmap[a]['sjis']), bytes.fromhex(cmap[b]['sjis'])) for a, b in PAIRS]
    mcodes = [int(mk[c]['sjis'], 16) for c in MARK_CH]
    mdiv = int(mk[DIV_CH]['sjis'], 16) if with_div else 0
    sadan = bytes.fromhex(cmap['사']['sjis'] + cmap['단']['sjis'])
    fr = sorted([[(a + 3) & ~3, b] for a, b in free if b - ((a + 3) & ~3) >= 16], key=lambda x: -(x[1] - x[0]))
    # 코드 크기 재기
    probe = build(base, base + 0x1000, [(base + 0x2000, len(keys))], keys, mcodes, josa, mdiv, sadan)
    csz = len(probe[base])
    if not fr or fr[0][1] - fr[0][0] < csz:
        raise SystemExit('⛔조사 훅 코드 자리 없음 %d B' % csz)
    code_at = fr[0][0]; fr[0][0] += (csz + 3) & ~3
    fr.sort(key=lambda x: -(x[1] - x[0]))
    nl = 0; need_keys = len(keys)
    # 데이터 블록: SAVE 12 + DESC 8*(목록수+1) + MARK 24 — 목록 수는 나중에 정해지니 넉넉히 4개분
    dsz = 12 + 8 * 5 + 24 + 8
    di = next(i for i, (a, b) in enumerate(fr) if b - a >= dsz)
    data_at = fr[di][0]; fr[di][0] += dsz
    lists = []
    if ext_lists:                                  # ★받침 목록은 SATURN.F12(LWRAM) 빈 한자 칸에(세 파일 공용)
        for addr, cap in ext_lists:
            if need_keys <= 0: break
            c = min(cap, need_keys); lists.append((addr, c)); need_keys -= c
        fr = []
    for a, b in sorted(fr, key=lambda x: -(x[1] - x[0])):
        if need_keys <= 0 or len(lists) == 4:
            break
        cap = min((b - a) // 2, need_keys)
        if cap <= 0:
            continue
        lists.append((base + a, cap)); need_keys -= cap
    if need_keys > 0:
        raise SystemExit('⛔받침 목록 자리 부족 %d개' % need_keys)
    o = build(base + code_at, base + data_at, lists, keys, mcodes, josa, mdiv, sadan)
    # ★sprintf 리터럴은 «훅을 쓰기 전»에 잡는다 — 감싸기 안의 진짜 sprintf 리터럴까지 바꾸면 무한 재귀
    lits0 = _I.pc_literals(bytes(d), base, SPRINTF)
    rec = {'regions': [], 'lits': [], 'keys': len(keys), 'code': base + code_at, 'ext': {}}
    for addr, blob in o.items():
        off = addr - base
        if not (0 <= off < len(d)):
            rec['ext'][str(addr)] = blob.hex(); continue          # LWRAM(F12) 쪽 — 빌더가 글꼴에 쓴다
        d[off:off + len(blob)] = blob
        rec['regions'].append([off, off + len(blob)])
    for L in lits0:
        assert not any(a <= L < b for a, b in rec['regions']), ('훅 구역 안 리터럴', L)
        d[L:L + 4] = struct.pack('>I', base + code_at)
        rec['lits'].append(L)
    # 감싸기 안의 sprintf 리터럴은 진짜 sprintf 를 가리켜야 한다
    assert _I.pc_literals(bytes(d), base, SPRINTF), '감싸기 안 sprintf 리터럴 없음'
    assert all(a <= L < b for L in _I.pc_literals(bytes(d), base, SPRINTF) for a, b in [next(r for r in rec['regions'] if r[0] <= L < r[1])]), '감싸기 밖에 sprintf 리터럴이 남음'
    return rec
