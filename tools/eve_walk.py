# -*- coding: utf-8 -*-
""".EVE 바이트코드 걷기 — 해석기 역어셈블로 밝힌 명령 형식 (2026-12-22)

  python tools/eve_walk.py        # 40개 파일 전체를 걸어 보고 -> work/eve_walk.json

해석기 = TA_MAIN 0x0607D804 (FIELD) · NAI_MAIN (START) · SPE_MAIN (SPEECH·DUNGEON). 코드는 같고 높은 명령 표만 다르다.
· 낮은 명령 0x00~0x1F (표 A 를 JMP)
    00·02·04·08·09~10·15~1F 인자 없음 | 01·05 = 식 + 주소(u16) «거짓이면 점프» | 03 = 식 (복귀)
    06 = 주소(u16) 점프 | 07 = 주소(u16) 호출 | 11~14 = 변수 대입: 식(번호) + 연산자 1B + (1C·1D 면 식 | 1E·1F 없음 | 그 밖은 식)
· 식 (0x0607D928) — 0x00 에서 끝. 항: 10 u16 상수 / 11~1F 식 + 닫는 토큰 1B (변수) / 24 식 + 닫는 토큰 (괄호)
    / 21 단항 − / 0x80 이상 = 식 안에서 명령 하나 실행. 연산자 20 21 22 23 26 27 28 29~2E 30.
· 높은 명령 0x80~ (표 B 를 JSR): 인자 = b(1) w(2) l(4) E(식) S(NUL 끝 문자열) T(대사 문자열)
· 대사 문자열(85·BE): 0x00 에서 끝. 0x13 XX·0x80~0x9F·0xE0~0xFF 는 2바이트.
⛔주소 인자 = 낮은 명령 01·05·06·07 의 u16 «만». 높은 명령의 w 가 주소인지는 따로 확인 전까지 «주소 아님».
"""
import os, sys, json, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)

COMMON = {0x80: '', 0x81: '', 0x82: '', 0x83: '', 0x84: 'E', 0x85: 'T', 0x86: '', 0x87: 'b', 0x88: 'w',
          0x8E: 'b', 0x8F: 'EES', 0x93: '', 0x94: '', 0x95: 'b', 0xA4: '', 0xA5: 'wb', 0xA6: 'wbb',
          0xC6: 'wbb', 0xCA: 'ww', 0xCB: 'w'}
FMT = {
    'TA': {**COMMON, **{0x8A: 'b', 0x91: 'w', 0x92: '', 0xA2: '', 0xA3: 'w', 0xA9: 'b', 0xC0: '', 0xC1: 'bw',
                         0xC2: '', 0xC3: 'bw', 0xC4: 'bw', 0xC5: 'w', 0xC7: '', 0xC8: '', 0xC9: '', 0xCC: 'b',
                         0xCD: 'b', 0xF0: 'wE'}},
    'NAI': {**COMMON, **{0x89: 'b', 0x8A: 'b', 0x90: 'w', 0x91: 'w', 0x92: '', 0x98: 'E', 0x99: '', 0x9A: 'b',
                          0x9B: '', 0x9C: '', 0xA0: 'Eb', 0xA1: 'b', 0xA2: '', 0xA3: 'w', 0xA7: '', 0xA8: 'ww',
                          0xA9: 'b', 0xCC: 'b'}},
    'SPE': {**COMMON, **{0x89: 'b', 0x91: 'w', 0x92: '', 0x96: 'b', 0x9E: '', 0x9F: 'w', 0xA0: 'Eb', 0xA3: 'w',
                          0xAA: 'b', 0xAB: 'b', 0xAC: 'b', 0xAD: 'b', 0xAE: '', 0xAF: 'b', 0xB0: 'E', 0xB1: 'E',
                          0xB2: '', 0xB3: '', 0xB4: '', 0xB5: 'b', 0xB6: 'bbb', 0xB7: 'b', 0xB8: '', 0xB9: 'bbb',
                          0xBA: 'bw', 0xBB: 'b', 0xBC: 'E', 0xBD: 'E', 0xBE: 'T', 0xBF: ''}},
}
NOARG_LOW = {0x00, 0x02, 0x04, 0x08} | set(range(0x09, 0x11)) | set(range(0x15, 0x20))


def kind(fn):
    return 'TA' if fn.startswith('FIELD') else 'NAI' if fn.startswith('START') else 'SPE'


class Walk:
    def __init__(self, d, k):
        self.d, self.f, self.ptrs, self.texts, self.err = d, FMT[k], [], [], None

    def nx(self):
        b = self.d[self.i]; self.i += 1; return b

    # ── 식
    def expr(self):                      # D928
        t = self.nx()
        while True:
            t = self.l1(t)
            if t == 0: return
    def l1(self, t):                     # D96C
        t = self.l2(t)
        if t in (0x26, 0x27, 0x28): t = self.l2(self.nx())
        return t
    def l2(self, t):                     # D9A8
        t = self.l3(t)
        if 0x29 <= t <= 0x2E: t = self.l3(self.nx())
        return t
    def l3(self, t):                     # DA2C
        t = self.l4(t)
        while t in (0x20, 0x21): t = self.l4(self.nx())
        return t
    def l4(self, t):                     # DA60
        t = self.l5(t)
        if t == 0x30: t = self.l6(self.nx())
        return t
    def l5(self, t):                     # DA88
        t = self.l6(t)
        if t in (0x22, 0x23): t = self.l6(self.nx())
        return t
    def l6(self, t):                     # DAC8
        t = self.l7(t)
        if t >= 0x80:
            self.i -= 1; self.op(); t = self.nx()
        return t
    def l7(self, t):                     # DAF0
        t = self.l8(t)
        if t == 0x24:
            self.l1(self.nx()); t = self.nx()
        return t
    def l8(self, t):                     # DB08
        t = self.l9(t)
        if 0x10 <= t < 0x20:
            if t == 0x10:
                self.i += 2; t = self.nx()
            else:
                self.l1(self.nx()); t = self.nx()
        return t
    def l9(self, t):                     # DB58
        if t == 0x21:
            self.l6(self.nx()); self.nx(); t = self.d[self.i]
        return t

    # ── 명령 하나
    def op(self):
        at = self.i; c = self.nx()
        if c < 0x20:
            if c in NOARG_LOW: return
            if c in (0x01, 0x05): self.expr(); self.addr(); return
            if c == 0x03: self.expr(); return
            if c in (0x06, 0x07): self.addr(); return
            if 0x11 <= c <= 0x14:
                self.expr(); o = self.nx()
                if o in (0x1E, 0x1F): return
                self.expr(); return
            raise ValueError('낮은 명령 %02X @%d' % (c, at))
        if c < 0x80:
            raise ValueError('명령 자리에 %02X @%d' % (c, at))
        if c not in self.f:
            raise ValueError('모르는 높은 명령 %02X @%d' % (c, at))
        for a in self.f[c]:
            if a == 'b': self.i += 1
            elif a == 'w': self.i += 2
            elif a == 'l': self.i += 4
            elif a == 'E': self.expr()
            elif a == 'S':
                while self.nx(): pass
            elif a == 'T': self.text(c)

    def addr(self):
        p = self.i; v = struct.unpack_from('<H', self.d, p)[0]; self.i += 2
        self.ptrs.append([p, v])

    def text(self, c):
        a = self.i
        while True:
            b = self.nx()
            if b == 0: break
            if b == 0x13 or 0x80 <= b <= 0x9F or b >= 0xE0: self.i += 1
        self.texts.append([a, self.i - 1, c])     # 본문 [a, 종단자 자리)

    def run(self):
        self.i = 0; self.ops = []
        try:
            while self.i < len(self.d):
                if all(x == 0 for x in self.d[self.i:]): break      # 꼬리 0 채움
                self.ops.append(self.i); self.op()
        except (ValueError, IndexError) as ex:
            self.err = '%s (위치 %d / %d)' % (ex, self.i, len(self.d))
        return self


def main():
    out = {}
    import eve
    jt = eve.load_tables(open(os.path.join(ROOT, 'work/jp/NAI_MAIN.BIN'), 'rb').read())
    for fn in sorted(os.listdir(os.path.join(ROOT, 'work/jp'))):
        if not fn.endswith('.EVE'): continue
        d = open(os.path.join(ROOT, 'work/jp', fn), 'rb').read()
        w = Walk(d, kind(fn)).run()
        ex = {a for a, b in eve.strings(d, *jt)}
        got = {a for a, b, c in w.texts}
        print('%-13s %-3s 명령 %5d 주소 %4d 문자열 %4d | 추출기와 차이: 걷기만 %d 추출만 %d %s'
              % (fn, kind(fn), len(w.ops), len(w.ptrs), len(w.texts), len(got - ex), len(ex - got), w.err or '✅끝까지'))
        out['/' + fn] = dict(ptrs=w.ptrs, texts=w.texts, err=w.err)
    json.dump(out, open(os.path.join(ROOT, 'work', 'eve_walk.json'), 'w'), indent=0)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.path.insert(0, HERE)
    main()
