# -*- coding: utf-8 -*-
"""번역한 TSV 를 모아 검증하고 `work/kr_text.json` 으로 합친다.

  python tools/merge_tr.py

입력 = `my files/번역/**/*.tsv` (사람이 `ko` 칸을 채운 것)
      + `tools/tr_*.py` (이름·아이템·UI 표)

## 검사하는 것
1. **id 가 코퍼스에 있는가** — 없는 id 는 되넣을 자리가 없다.
2. **예산(바이트)** — 넘치면 잘린다.
3. **제어 토큰 보존** — `<XX>` 와 `%s`·`%ld`·`%2d` 는 원문과 «개수가 같아야» 한다.
   서식이 빠지면 이름·숫자가 안 들어가고, 늘면 엉뚱한 값을 읽는다.
4. **줄 수** — `|`(개행) 개수가 원문보다 늘면 창 밖으로 밀린다.

## 바이트 세는 법
`BT_MSG`·실행파일은 **평문 Shift-JIS** 다.
  · 반각 ASCII = **1 B**  (번역문의 `?`·`.`·숫자는 반각이라 싸다)
  · 한글·전각기호 = **2 B** (한글은 한자 칸의 SJIS 코드를 쓴다)
`.EVE` 는 계산이 «완전히 다르다» → `eve` 모드.
  · 1바이트 사용자표(128칸)에 있으면 **1 B**, 없으면 **2 B**
  · `<XX>` 제어코드 = **1 B**
  · ⚠️**반각 ASCII 를 쓸 수 없다** (`0x00~0x3F` 가 전부 제어코드)
  배정표는 `tools/onebyte.py` 가 만든 `work/onebyte.json` 하나에서만 온다.
"""
import io, json, os, re, sys, glob

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'my files', '번역')
OUT = os.path.join(ROOT, 'work', 'kr_text.json')
NL = '|'
CTRL = re.compile(r'<[0-9A-F]{2}>')
import onebyte
import tables as _T
ONE = onebyte.load()
FMT = re.compile(r'%(?:\d+)?(?:s|d|ld|2d|X|x)')


def nbytes(s):
    """평문 SJIS 기준 바이트 수 (개행 `|` 는 1 B)"""
    n = 0
    for c in s:
        n += 1 if (c.isascii() or c == NL) else 2
    return n


def norm(s):
    """TSV 와 같은 표기로 맞춘다 — ⚠️코퍼스 원문은 개행이 «진짜 \\n» 이고
    TSV 는 `|` 다. 정규화하지 않으면 「줄 수 늘어남」 거짓 경보가 쏟아진다.

    ★★`\\r` 도 **개행이다** — 지우면 안 된다 (2026-08-24 실기 버그).
      `work/exe_text.json` 은 원본의 `0x0A` 를 `\\r` 로 담아 뒀는데 여기서 그걸
      **삭제**하고 있었다. 그 바람에 `ja` 에 `|` 가 사라져 번역자도 줄을 못 나눴고,
      `insert.py` 는 `|` -> `0x0A` 로만 되돌리므로 **줄바꿈 없는 채로 기록**됐다.
      실행파일 설명창은 «20 B(전각 10칸) × 3줄» 고정이라 글자가 창 밖으로 밀린다.
      증상: 전투 「작전선택」에서 `第１戦列`·`第２戦列` 설명이 안 뜬다. 24행이 당했다.
    """
    return (s or '').replace('\r\n', NL).replace('\r', NL).replace('\n', NL)


def corpus():
    """id -> (원문, 예산, 모드)"""
    out = {}
    for r in json.load(io.open(os.path.join(ROOT, 'work', 'eve_text.json'), encoding='utf-8')):
        out['%s#%d' % (r['file'], r['idx'])] = (norm(r['ja']), r['len'], 'eve')
    for r in json.load(io.open(os.path.join(ROOT, 'work', 'table_text.json'), encoding='utf-8')):
        if 'BT_MSG' in r['file']:
            out['%s#%d' % (r['file'], r['rec'])] = (norm(r['ja']), r['max'], 'sjis')
        else:
            # ★★`max` 는 «필드 폭»이지 «써도 되는 길이»가 아니다.
            #   `tables.SAFE` 가 «종단자 자리를 남겨야 하는 필드»를 들고 있다.
            #   ⛔`/ITEM.BIN name` 을 폭 16 B 까지 꽉 채웠더니 그 아이템을 쓸 때
            #     **실기가 멈췄다**(2026-09-02 제보: 마술사·팔콘 비전서).
            #     원본 일본판 최대 14 B / 영문판 15 B — 16 B 는 전례가 없었다.
            cap = min(r['max'], _T.SAFE.get((r['file'], r['field']), r['max']))
            out['%s#%d.%s' % (r['file'], r['rec'], r['field'])] = (norm(r['ja']), cap, 'sjis')
    # ⚠️`exe_msg` 와 `exe_text` 는 **같은 문자열을 다른 max 로** 들고 있다
    #   (`/0.BIN@17116` = 20 B vs 23 B). 되넣기는 «작은 쪽»에 걸리므로
    #   검사도 작은 쪽으로 해야 한다. 큰 값으로 재면 통과했다가 삽입에서 잘린다.
    for name in ('exe_msg.json', 'exe_text.json', 'extra.json'):
        p = os.path.join(ROOT, 'work', name)
        if os.path.exists(p):
            for r in json.load(io.open(p, encoding='utf-8')):
                k = '%s@%d' % (r['file'], r['off'])
                if k in out:
                    out[k] = (out[k][0], min(out[k][1], r['max']), 'sjis')
                else:
                    out[k] = (norm(r['ja']), r['max'], 'sjis')
    return out


EVE_W, EVE_H = 18, 3


def eve_lines(s):
    """`.EVE` 대사창에서 **실제로 몇 줄로 그려지는가**

    ★창 크기는 원문 통계로 실측했다(`work/eve_text.json` 11,988문장).
      `<0D>` 로 나눈 조각의 글자 수를 세면 **19자와 37자가 정확히 0줄**이다
      (18자 773줄 → 19자 0줄 → 20자 183줄 / 36자 216줄 → 37자 0줄 → 38자 100줄).
      원문 작성자가 **18자에서 접히는 창**을 알고 쓴 지문이다.
      폭 18로 접으면 표시 줄 수가 최대 3줄(4줄은 8건뿐), 폭 17이면 4줄이 437건 —
      **폭 18 · 3줄**만 앞뒤가 맞는다.
    ⚠️`.EVE` 본문은 전각뿐이라 «글자 수 = 칸 수» 다.
    """
    n = 0
    for p in s.split('<0D>'):
        n += max(1, -(-len(CTRL.sub('', p)) // EVE_W))
    return n


def nofont(s):
    """★폰트가 못 그리는 글자 — **빌드가 아니라 검사에서 걸려야 한다**.
    (`ㅋ` 같은 한글 «자모»는 Shift-JIS 에 없어 되넣기에서 터진다.)"""
    import charmap as C
    import font as F
    out = []
    for c in C.norm(s):
        if c.isascii() or ('가' <= c <= '힣'):
            continue
        try:
            if F.index_of(c) is None:
                out.append(c)
        except Exception:
            out.append(c)
    return sorted(set(out))


# ★★화면 폭 상한(px) — **바이트 예산과 별개인 제약**이다. 파일마다 창이 다르다.
#   원문 전 행을 실측해 얻은 최대값이다 (`BT_MSG` 240=전각20칸 / `BT_MSGW` 204).
#   평문 SJIS 는 반각 6 px · 전각 12 px 라 「부호를 반각으로」·「부호 뒤 공백 삭제」가 각 6 px.
#   ⛔예산 검사로는 원리상 안 잡힌다 — 2026-08-24 실기: 전투 대사가 얼굴판을 덮었다.
SCREEN_PX = {'/BT_MSG.BIN': 240, '/BT_MSGW.BIN': 204}


def check(i, ja, ko, budget, mode='sjis'):
    bad = []
    cap = SCREEN_PX.get(str(i).split('@')[0])
    if cap:
        for k, seg in enumerate(CTRL.sub('', ko).split(NL)):
            px = sum(6 if c.isascii() else 12 for c in seg)
            if px > cap:
                bad.append('%d번째 줄이 창을 넘음 %dpx > %dpx' % (k + 1, px, cap))
    nf = nofont(ko)
    if nf:
        bad.append('⛔폰트에 없는 글자 %s' % ''.join(nf))
    if mode == 'eve':
        ko = onebyte.eve_norm(ko)
    b = onebyte.nbytes(ko, ONE) if mode == 'eve' else nbytes(ko)
    if mode == 'eve':
        half = sorted(set(c for c in CTRL.sub('', ko) if c.isascii()))
        if half:
            bad.append('⛔.EVE 는 반각을 못 쓴다 %s' % ''.join(half))
    # ★2026-12-22 `.EVE` 는 파일을 다시 짜고 주소를 고친다(tools/eve_ptr.py) — 바이트 예산 없음.
    #   줄 나누기·쪽 나누기도 빌더(tools/eve_layout.py)가 한다. ⛔문장을 줄이지 않는다.
    if b > budget and mode != 'eve':
        bad.append('예산 %dB > %dB' % (b, budget))
    if mode == 'eve':
        # ★`<0D>` 는 «개수»를 맞추면 안 된다 — 게임이 **폭 18자로 자동 줄바꿈**하고,
        #   한글은 글자 폭이 달라 끊는 자리가 원문과 다르다. 재는 건 «표시 줄 수».
        # ⚠️상한은 «원문 줄 수»가 아니라 **창의 줄 수**다. 원문이 1줄이어도
        #   창이 3줄이면 2줄짜리 번역은 멀쩡하다. (원문이 창을 넘는 8건은 원문을 상한으로)
        a, b2 = eve_lines(ja), eve_lines(ko)
        if False and b2 > max(a, EVE_H):     # ★12-22 쪽 나누기는 빌더가 한다
            bad.append('창을 넘음 %d -> %d줄 (창 %d자×%d줄)' % (a, b2, EVE_W, EVE_H))
        f = lambda t: sorted(x for x in CTRL.findall(t) if x != '<0D>')
        if f(ja) != f(ko):
            bad.append('제어코드 다름 %s -> %s' % (f(ja), f(ko)))
    elif sorted(CTRL.findall(ja)) != sorted(CTRL.findall(ko)):
        bad.append('제어코드 다름 %s -> %s' % (CTRL.findall(ja), CTRL.findall(ko)))
    if sorted(FMT.findall(ja)) != sorted(FMT.findall(ko)):
        bad.append('서식 다름 %s -> %s' % (FMT.findall(ja), FMT.findall(ko)))
    if mode != 'eve' and ko.count(NL) > ja.count(NL):
        bad.append('줄 수 늘어남 %d -> %d' % (ja.count(NL), ko.count(NL)))
    # ★★«고정 격자» 문자열만 줄 단위로 잰다.
    #   판별 = 원문이 예산을 **정확히** 채우고 줄이 둘 이상이며 **모든 줄 길이가 같다**.
    #   (전투 대사 `BT_MSG` 처럼 예산이 남는 가변 문자열은 줄을 합쳐도 된다)
    #   줄을 빼먹거나 한 줄이 원문보다 길면 글자가 창 밖으로 밀린다.
    #   ⛔「예산(총 바이트)」 검사로는 원리상 안 잡힌다 → 2026-08-24 실기 버그
    _l = ja.split(NL)
    if mode != 'eve' and len(_l) >= 2 and nbytes(ja) == budget \
            and len(set(nbytes(x) for x in _l)) == 1:
        if ko.count(NL) < ja.count(NL):
            bad.append('줄 수 줄어듦 %d -> %d (창이 고정 줄이다)'
                       % (ja.count(NL), ko.count(NL)))
        else:
            for k, (a, b3) in enumerate(zip(ja.split(NL), ko.split(NL))):
                if nbytes(b3) > nbytes(a):
                    bad.append('%d번째 줄이 김 %dB > %dB' % (k + 1, nbytes(b3), nbytes(a)))
    return bad


_JPB = {}


def ui_too_wide(i, ja, ko):
    """★12-22 대사창(원래 끝 15 00) 밖 문자열 중 «원문 한 줄 8자 이하»(메뉴·제목·칸)는
    폭(px, 전각 12·반각 6)이 원문 줄 폭을 넘으면 안 된다 — 창·칸이 원문 폭에 고정
    (하스피 «마법 목록» 메뉴 창 넘침). 대사·긴 문장은 해당 없음."""
    if '@' not in i or '.EVE' in i:
        return False
    f, off = i.split('@'); off = int(off)
    if f not in _JPB:
        _JPB[f] = open(os.path.join(ROOT, 'work', 'jp', f.lstrip('/')), 'rb').read()
    d = _JPB[f]
    t = next((x for x in range(off, min(len(d), off + 600)) if d[x] in (0, 0x15)), None)
    if t is None or d[t] == 0x15:
        return False
    px = lambda s: sum(6 if c.isascii() else 12 for c in CTRL.sub('', s))
    jl, kl = ja.split(NL), ko.split(NL)
    if max(len(CTRL.sub('', x)) for x in jl) > 8:
        return False
    if len(kl) != len(jl):
        return True
    return any(px(b) > px(a) for a, b in zip(jl, kl))


def tr_rows(cor):
    """★번역표 모듈(`tr_*.py`)에서 온 행 -> {id: 번역}

    ⚠️이걸 빠뜨리면 **이름·성·병종·마법·아이템·UI 1,193행이 통째로 안 들어간다**
      (실기에서 `ドーラ` 가 그대로 나왔다). 번역이 TSV 가 아니라 «모듈»에 사는 갈래다.
    """
    import tr_names, tr_castle, tr_job, tr_magic, tr_item
    try:
        import tr_ui
    except ImportError:
        tr_ui = None
    out = {}
    for i, (ja, budget, mode) in cor.items():
        if '#' in i:
            f, rest = i.split('#', 1)
            rec = int(rest.split('.')[0])
            fl = rest.split('.', 1)[1] if '.' in rest else 'name'
            v = None
            if f == '/DF.BIN':
                v = tr_names.NAMES.get(rec)
            elif f == '/CASTLE.BIN':
                v = tr_castle.CASTLES.get(rec)
            elif f == '/HEISYU.BIN':
                v = tr_job.HEISYU.get(rec)
            elif f == '/JOB.BIN':
                v = tr_job.JOB.get(rec)
            elif f == '/MAGIC.BIN':
                v = tr_magic.TARGETS.get(ja) if fl == 'target' else tr_magic.NAMES.get(rec)
            elif f == '/ITEM.BIN':
                v = (tr_item.KINDS.get(ja) if fl == 'kind' else
                     {'name': tr_item.NAMES, 'desc1': tr_item.DESC1,
                      'desc2': tr_item.DESC2}[fl].get(rec))
            if v:
                out[i] = v
        elif tr_ui and ja in tr_ui.UI and tr_ui.UI[ja]:
            out[i] = tr_ui.UI[ja]
    return out


def main():
    cor = corpus()
    kr, dup, miss, bad = {}, 0, [], []
    ntr = nbad = 0
    for i, ko in tr_rows(cor).items():
        ja, budget, mode = cor[i]
        if check(i, ja, ko, budget, mode):
            nbad += 1; continue
        kr[i] = ko; ntr += 1
    files = sorted(glob.glob(os.path.join(SRC, '**', '*.tsv'), recursive=True))
    _sp = os.path.join(ROOT, 'work', 'space_restore.json')
    SPACE = json.load(io.open(_sp, encoding='utf-8')) if os.path.exists(_sp) else {}
    nsp = [0]
    OVER = {}
    for p in files:
        for l in list(io.open(p, encoding='utf-8'))[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if not c[0] or not c[5]:
                continue
            i, ko = c[0], c[5]
            if i not in cor:
                miss.append((os.path.basename(p), i)); continue
            ja, budget, mode = cor[i]
            # ★trim.py 가 지운 띄어쓰기를 되살린 문장(tools/restore_spaces.py)을 먼저 써 본다.
            #   실행 파일처럼 아직 예산이 있는 갈래는 넘치면 지금 문장을 둔다.
            r = SPACE.get(i)
            if r and r != ko and ui_too_wide(i, ja, r):
                r = None                                # 메뉴·제목·칸은 원문 폭을 넘기지 않는다
            if r and r != ko and not check(i, ja, r, budget, mode):
                ko = r; nsp[0] += 1
            e = check(i, ja, ko, budget, mode)
            # ★12-22 실행 파일(평문 SJIS) 줄이 «예산만» 넘치면 버리지 말고 옮기기 대상으로 넘긴다
            #   (insert.relocate_exe 가 묶음 다시 채우기로 넣는다). ⛔버리면 그 줄이 일본어로 남는다.
            if e and mode != 'eve' and all(x.startswith('예산') for x in e) and not i.endswith(('.name', '.kind', '.desc1', '.desc2', '.target')) and '@' in i:
                OVER[i] = ko
                kr[i] = ko
                continue
            if e:
                bad.append((os.path.basename(p), i, ja[:24], ko[:24], '; '.join(e))); continue
            if i in kr and kr[i] != ko:
                dup += 1
            kr[i] = ko
    print('번역표 모듈 %d행(검사 실패 %d) + 번역 TSV %d개 -> 유효 %d행 (띄어쓰기 되살림 %d / 후보 %d)'
          % (ntr, nbad, len(files), len(kr), nsp[0], len(SPACE)))
    if miss:
        print('\n★코퍼스에 없는 id %d개' % len(miss))
        for x in miss[:8]:
            print('   %-26s %s' % x)
    if bad:
        print('\n★검사 실패 %d행' % len(bad))
        for x in bad[:20]:
            print('   %-24s %-26s' % (x[0], x[1]))
            print('      원문 %s' % x[2])
            print('      번역 %s' % x[3])
            print('      -> %s' % x[4])
    if dup:
        print('\n⚠️같은 id 에 다른 번역 %d건 (뒤엣것을 썼다)' % dup)
    json.dump(kr, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(OVER, io.open(os.path.join(ROOT, 'work', 'kr_over.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('예산만 넘쳐 옮기기로 넘긴 실행 파일 줄 %d' % len(OVER))
    print('\n-> %s' % OUT)


if __name__ == '__main__':
    main()
