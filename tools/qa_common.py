# -*- coding: utf-8 -*-
r"""번역 기본 전수 검사 공용 (2026-12-01, 하스피 «번역받으면 … 기본으로 다 검사해 기본 번역 규칙으로 박아놔»)
  메모리 feedback_default_translation_qa · 진여신 smt2 tools/qa12.py 에서 일반화.
  R = {id: (jp, ko)} · 프로젝트가 넘기는 것: tok(토큰 정규식) · speaker(jp/ko → 화자 또는 None) · width(id, jp, ko) → [(줄, 폭, 예산)] 문제 목록
  검사: 형식·토큰·이름갈림·용어갈림(같은 원문 다른 번역)·화자 이름·조사 받침·남은 원문·말투(보고만)·줄바꿈 이음매·부호 뒤 공백·폭
  run(R, ...) → {종류: [행…]} , write(dir, res) → work/review/qa_<종류>.tsv"""
import os, re, collections, difflib

HIRA = re.compile(r'[ぁ-ゟ]')
KATA = re.compile(r'[ァ-ヶ][ァ-ヶー・＝]{2,}')
JPCH = re.compile(r'[ぁ-ゟァ-ヺ一-鿿々]')
K2H = dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ',
               '아이우에오카키쿠케코사시스세소타치츠테토나니누네노하히후헤호마미무메모야유요라리루레로와오가기구게고자지즈제조다지즈데도바비부베보파피푸페포부'))
SMALL = {'ャ': 'ㅑ', 'ュ': 'ㅠ', 'ョ': 'ㅛ', 'ァ': 'ㅏ', 'ィ': 'ㅣ', 'ゥ': 'ㅜ', 'ェ': 'ㅔ', 'ォ': 'ㅗ'}
CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'; JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'; JONG = ' ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'
NL = ('{n}',)
HANJA_GLOSS = re.compile(r'[（(][一-鿿々〆]+[）)]')     # 하스피 12-01: 한자 병기는 기본으로 지움(빌더 정규화)
PUNCT = ',.!?:;)]}~、。，．！？：；）］｝」』】〉》”’…‥・～'
POLITE = re.compile(r'(니다|니까|세요|에요|예요|해요|어요|아요|지요|죠|군요|네요|나요|가요|래요|게요|까요|십시오|시오|ㅂ죠)[!?.…！？。」』]*$')
JOSA_HEAD = re.compile(r'^(은|는|을|를|에|에서|에게|의|와|과|로|으로|까지|부터|처럼|보다|입니다|습니다|니다|이다)(?=[ 　,.!?…、。！？」』{]|$)')   # 이·가·도·만 은 지시어·낱말과 겹쳐 뺌


def jamo(s):
    o = []
    for c in s:
        n = ord(c) - 0xAC00
        if 0 <= n < 11172: o += [CHO[n // 588], JUNG[n % 588 // 28]] + ([JONG[n % 28]] if n % 28 else [])
        else: o.append(c)
    return ''.join(o)


def approx(k):
    o = []
    for c in k:
        if c in K2H: o.append(jamo(K2H[c]))
        elif c in SMALL and o: o[-1] = o[-1][:-1] + SMALL[c]
        elif c == 'ン': o.append('ㄴ')
        elif c == 'ッ': o.append('ㅅ')
    return ''.join(o)


def bat(ch):
    if not '가' <= ch <= '힣': return None
    f = (ord(ch) - 0xAC00) % 28; return 0 if f == 0 else (2 if f == 8 else 1)


class QA:
    def __init__(self, R, tok, speaker=None, width=None, glyph_ok=None):
        self.R = R; self.TOK = re.compile(tok); self.speaker = speaker; self.width = width; self.glyph_ok = glyph_ok

    def plain(self, s): return self.TOK.sub(' ', s)

    # 형식·토큰
    def tokens(self):
        out = []
        for i, (jp, ko) in self.R.items():
            if not ko.strip(): out.append((i, '빈 번역', jp)); continue
            a = [t for t in self.TOK.findall(jp) if t not in NL]; b = [t for t in self.TOK.findall(ko) if t not in NL]   # 줄바꿈 수는 폭·줄 수 검사에서
            if collections.Counter(a) != collections.Counter(b): out.append((i, '토큰 개수 다름 %s / %s' % (a, b), ko))
            elif a != b: out.append((i, '토큰 순서 다름', ko))
            for q in ('「」', '『』'):
                if jp.count(q[0]) != ko.count(q[0]) or jp.count(q[1]) != ko.count(q[1]): out.append((i, '%s 개수 다름' % q, ko))
        return out

    # 이름 갈림(원문 가타카나 3자+ → 번역 표기)
    def grams(self, t):
        out = set()
        for seg in re.findall(r'[가-힣A-Za-zＡ-Ｚ]+(?:[ 　][가-힣A-Za-zＡ-Ｚ]+){0,2}', self.plain(t)):
            w = re.split(r'[ 　]', seg)
            for a in range(len(w)):
                for b in range(a + 1, len(w) + 1):
                    s = ' '.join(w[a:b])
                    if len(s.replace(' ', '')) >= 2: out.add(s)
                    if b == a + 1 and len(w[a]) > 2: out.add(w[a][:-1])
                    if b == a + 1 and len(w[a]) > 3: out.add(w[a][:-2])
        return out

    def names(self):
        occ = collections.defaultdict(list)
        for i, (jp, ko) in self.R.items():
            for k in set(KATA.findall(self.plain(jp))):
                k = k.strip('・＝')
                if len(k.replace('ー', '').replace('・', '')) >= 3: occ[k].append(i)
        out = []
        for k, ids in sorted(occ.items(), key=lambda x: -len(x[1])):
            ap = approx(k.replace('・', '').replace('＝', ''))
            if len(ap) < 3: continue
            pick = collections.defaultdict(list)
            for i in ids:
                best = (0, None)
                for g in self.grams(self.R[i][1]):
                    r = difflib.SequenceMatcher(None, jamo(g.replace(' ', '')), ap).ratio()
                    if r > best[0]: best = (r, g)
                if best[0] >= 0.6: pick[best[1].replace(' ', '')].append(i)
                else: pick['(못 찾음)'].append(i)
            order = sorted(pick, key=lambda v: -len(pick[v]))
            for v in order[1:]:
                for u in order:
                    if u != v and u in pick and v in pick and len(pick[u]) >= len(pick[v]) and (v.startswith(u) or u.startswith(v)):
                        pick[u] += pick.pop(v); break
            real = {v: l for v, l in pick.items() if v != '(못 찾음)'}
            if len(real) >= 2 or ('(못 찾음)' in pick and len(ids) >= 2 and len(pick['(못 찾음)']) * 3 >= len(ids)):
                out.append((k, len(ids), ' / '.join('%s×%d(%s)' % (v, len(l), ','.join(l[:3])) for v, l in sorted(pick.items(), key=lambda x: -len(x[1])))))
        return out

    # 같은 원문(짧은 낱말 줄 = 용어·이름) 다른 번역
    def terms(self):
        m = collections.defaultdict(collections.Counter)
        for i, (jp, ko) in self.R.items():
            k = self.plain(jp).strip(' 　')
            if k and len(k) <= 14 and not re.search(r'[。、！？]', k): m[k][self.plain(ko).strip(' 　')] += 1
        return [(k, ' / '.join('%s×%d' % x for x in c.most_common())) for k, c in m.items() if len(c) >= 2]

    def speakers(self):
        if not self.speaker: return []
        m = collections.defaultdict(collections.Counter)
        for i, (jp, ko) in self.R.items():
            a = self.speaker(jp); b = self.speaker(ko)
            if a: m[a][b or '(없음)'] += 1
        return [(k, ' / '.join('%s×%d' % x for x in c.most_common())) for k, c in m.items() if len(c) >= 2]

    def josa(self):
        out = []
        for i, (jp, ko) in self.R.items():
            for m in re.finditer(r'([가-힣]+)(을|를)(?=[ 　,.!?…、。！？」』{]|$)', ko):        # 은/는·와/과 는 활용형·낱말과 겹쳐 오탐 → 을/를만
                w = m.group(1); b = bat(w[-1]); j = m.group(2)
                if (w + j).endswith(('마을', '가을', '고을', '이을', '그을')): continue
                if b is not None and (j == '을') != bool(b): out.append((i, '%s+%s' % (w, j), ko))
        return out

    def hanja_gloss(self):
        return [(i, ' '.join(HANJA_GLOSS.findall(ko)), '빌더가 지움') for i, (jp, ko) in self.R.items() if HANJA_GLOSS.search(ko)]

    def leftover(self):
        out = []
        for i, (jp, ko) in self.R.items():
            k = HANJA_GLOSS.sub('', self.plain(ko))
            if JPCH.search(k): out.append((i, ''.join(sorted(set(JPCH.findall(k)))), ko))
        return out

    def glyphs(self):
        if not self.glyph_ok: return []
        out = []
        for i, (jp, ko) in self.R.items():
            bad = sorted({c for c in self.plain(ko) if not self.glyph_ok(c)})
            if bad: out.append((i, ' '.join('%s(U+%04X)' % (c, ord(c)) for c in bad), ko))
        return out

    def tone(self):
        """화자별 문장 끝(」 앞·。！？. 앞)만 존댓말/반말 집계 — 이름 줄·줄 중간은 안 셈(보고만)"""
        if not self.speaker: return []
        sp = collections.defaultdict(lambda: [0, 0, []])
        for i, (jp, ko) in self.R.items():
            a = self.speaker(ko)
            if not a: continue
            body = ko.split('{n}', 1)[1] if '{n}' in ko else ko
            body = self.plain(body.replace('{n}', ' '))
            for m in re.finditer(r'([가-힣]+)\s*[!?.…！？。]*\s*(?=[」』]|[.!?！？。](?:\s|$))', body):
                s = m.group(1)
                if POLITE.search(s): sp[a][0] += 1
                else:
                    sp[a][1] += 1
                    if len(sp[a][2]) < 5: sp[a][2].append('%s(%s)' % (i, s[-6:]))
        return [(k, '존댓말 %d · 반말 %d' % (v[0], v[1]), ','.join(v[2])) for k, v in sp.items() if min(v[0], v[1]) >= 2 and min(v[0], v[1]) / (v[0] + v[1]) >= 0.15]

    def joints(self, nl='{n}'):
        """줄바꿈 이음매(메모리 번역 조판 3단계): ① 다음 줄이 조사로 시작 ② 왼줄 끝 조각+오른줄 첫 조각을 붙인 낱말이
        번역 말뭉치 어딘가에 «한 낱말»로 있음 = 낱말 한복판 끊김. 왼줄이 공백으로 끝나면(원래 띄어 쓴 자리) 안 봄."""
        words = collections.Counter()
        for jp, ko in self.R.values():
            for wd in re.findall(r'[가-힣]+', self.plain(ko.replace(nl, ' '))): words[wd] += 1
        out = []
        for i, (jp, ko) in self.R.items():
            parts = ko.split(nl)
            for a, b in zip(parts, parts[1:]):
                L0 = self.plain(a); L = L0.rstrip(' 　'); Rr = self.plain(b).lstrip(' 　')
                if not L or not Rr: continue
                padded = L != L0                                           # 줄 끝 공백(고정 칸 채움일 수도) → 말뭉치 판정만
                m1 = re.search(r'([가-힣]+)$', L); m2 = re.match(r'([가-힣]+)', Rr)
                if not m1 or not m2: continue
                joined = m1.group(1) + m2.group(1)
                if (not padded and JOSA_HEAD.match(Rr)) or any(joined[:k] in words and len(joined[:k]) > len(m1.group(1)) for k in range(len(joined), len(m1.group(1)) + 1, -1)):
                    out.append((i, '…%s⏎%s…' % (L.rstrip()[-6:], Rr[:6]), ko))
        return out

    def punct_space(self):
        out = []
        for i, (jp, ko) in self.R.items():
            for p in self.TOK.split(ko):
                if re.search('[' + re.escape(PUNCT) + '][ 　](?![ 　])', p): out.append((i, '부호 뒤 공백(빌더가 지움)', ko)); break
        return out

    def run(self):
        res = {'토큰': self.tokens(), '이름갈림': self.names(), '용어갈림': self.terms(), '화자': self.speakers(), '조사': self.josa(),
               '한자병기': self.hanja_gloss(), '남은원문': self.leftover(), '글꼴밖': self.glyphs(), '말투': self.tone(), '줄바꿈': self.joints(), '부호공백': self.punct_space()}
        if self.width:
            w = []
            for i, (jp, ko) in self.R.items(): w += [(i,) + x for x in self.width(i, jp, ko)]
            res['폭'] = w
        return res


def write(d, res):
    os.makedirs(d, exist_ok=True)
    for k, rows in res.items():
        with open(os.path.join(d, 'qa_%s.tsv' % k), 'w', encoding='utf-8', newline='\n') as f:
            for r in rows: f.write('\t'.join(str(x) for x in r) + '\n')
    return {k: len(v) for k, v in res.items()}


# ── 이름 기준표(data/names.tsv: 원문·기준·변형) — 원문에 그 이름이 있는 줄에서만 변형 → 기준 ──
def load_names(path):
    T = []
    if not os.path.exists(path): return T
    for ln in list(open(path, encoding='utf-8'))[1:]:
        c = ln.rstrip(chr(10)).split(chr(9))
        if len(c) >= 3: T.append((c[0], c[1], [v for v in c[2].split(',') if v]))
    return T


def apply_names(jp, ko, T, log=None):
    for src, std, vs in T:
        if src not in jp: continue
        for v in vs:
            if v in ko:
                b1, b2 = bat(v[-1]), bat(std[-1])
                if b1 is not None and b2 is not None:                     # 변형이 한자 등(미번역)이면 받침 비교 안 함
                    assert bool(b1) == bool(b2) and (b1 == 2) == (b2 == 2), ('받침 다름 — 조사 손봐야', v, std)
                ko = ko.replace(v, std)
                if log is not None: log.append((src, v, std))
    return ko
