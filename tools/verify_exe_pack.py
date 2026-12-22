# -*- coding: utf-8 -*-
"""★실행 파일 «묶음 다시 채우기» 검산 (2026-12-22)
  python tools/verify_exe_pack.py <새 빌드 폴더> [<비교 빌드 폴더 = work/build>]
  ① 비교 빌드 대비 바뀐 바이트는 «다시 채운 묶음 구역» 또는 «고친 참조 칸»에만
  ② 고친 참조 칸 값 = 그 문자열의 새 주소, 새 주소의 바이트 = 넣은 문자열
  ③ 묶음 안 문자열을 가리키던 원본 참조는 하나도 빠짐없이 고쳐졌다(옛 주소 값이 남은 참조 0)
"""
import os, sys, json, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
BASE = {'/0.BIN': 0x06010000, '/TA_MAIN.BIN': 0x06060000, '/NAI_MAIN.BIN': 0x06060000,
        '/SPE_MAIN.BIN': 0x06060000, '/BTL_MAIN.BIN': 0x06060000}


def main(nb, ob):
    P = json.load(open(os.path.join(nb, 'exe_pack.json')))
    ok = True
    for f in BASE:
        n = open(nb + f, 'rb').read(); o = open(ob + f, 'rb').read(); jp = open(os.path.join(ROOT, 'work/jp') + f, 'rb').read()
        B = BASE[f]
        allow = bytearray(len(n)); bad = []
        runs = [r for r in P if r['file'] == f]
        for r in runs:
            allow[r['start']:r['stop']] = b'\x01' * (r['stop'] - r['start'])
            for p, off, blob, refs, k in r['place']:
                blob = bytes.fromhex(blob)
                if n[p:p + len(blob)] != blob: bad.append(('새 자리 바이트 다름', k))
                for L in refs:
                    allow[L:L + 4] = b'\x01' * 4
                    if struct.unpack_from('>I', n, L)[0] != B + p: bad.append(('참조 값 다름', k, L))
                # ③ 원본(비교 빌드)에서 이 문자열 시작을 가리키던 4정렬 자리는 전부 «고친 참조 칸»이어야
                pat = struct.pack('>I', B + off); i = o.find(pat)
                while i >= 0:
                    if i % 4 == 0 and i not in refs and not (r['start'] <= i < r['stop']):
                        bad.append(('안 고친 옛 참조', k, i, o[i - 8:i + 12].hex()))
                    i = o.find(pat, i + 1)
        # ★조사 훅 구역·돌린 sprintf 리터럴
        HK = json.load(open(os.path.join(nb, 'josa_hook.json'))) if os.path.exists(os.path.join(nb, 'josa_hook.json')) else {}
        if f in HK:
            h = HK[f]
            for a, b2 in h['regions']:
                allow[a:b2] = b'\x01' * (b2 - a)
            for L in h['lits']:
                allow[L:L + 4] = b'\x01' * 4
                if struct.unpack_from('>I', n, L)[0] != h['code']: bad.append(('돌린 리터럴 값 다름', L))
            real = [i for i in range(0, len(n) - 3, 4) if n[i:i + 4] == bytes.fromhex('06036734')]
            if not real or not all(any(a <= i < b2 for a, b2 in h['regions']) for i in real):
                bad.append(('진짜 sprintf 리터럴 위치 이상', real))
            print('    조사 훅: 구역 %d · 돌린 리터럴 %d · 감싸기 안 진짜 sprintf %d' % (len(h['regions']), len(h['lits']), len(real)))
        # ★8×8 이름 훅: 그리기 리터럴
        n8p = os.path.join(nb, 'name8_hook.json')
        for ff, litoff, a, ln, addr in (json.load(open(n8p))['sites'] if os.path.exists(n8p) else []):
            if ff == f:
                allow[litoff:litoff + 4] = b'\x01' * 4
                if struct.unpack_from('>I', n, litoff)[0] != addr: bad.append(('8x8 리터럴 값 다름', litoff))
                print('    8x8 이름 훅', hex(a), ln, 'B')
        # ★코드 상수 고침(code_patch.json)
        cpp = os.path.join(nb, 'code_patch.json')
        for ff, off, ln in (json.load(open(cpp)) if os.path.exists(cpp) else []):
            if ff == f:
                allow[off:off + ln] = b'\x01' * ln
                print('    코드 상수 고침', hex(off), n[off:off + ln].hex())
        # 제자리 문자열 구역: 비교 빌드 대비 바뀐 바이트는 «공백(0x20) → 줄바꿈(0x0D)» 만 허용
        WR = json.load(open(os.path.join(nb, 'exe_wrote.json')))
        sw = 0
        for k, (ff, off, t) in WR.items():
            if ff != f: continue
            for i in range(off, off + t):                 # 문자열 구역 안 = 번역 쓰기 자리(들여쓰기 삭제·줄바꿈 포함)
                if not allow[i] and n[i] != o[i]: allow[i] = 1; sw += 1
            if off + t < len(n) and not allow[off + t] and n[off + t] != o[off + t]:
                bad.append(('종단자 자리 바뀜', k))
        print('    제자리 문자열 구역 변경 바이트', sw)
        diff = [i for i in range(len(n)) if n[i] != o[i] and not allow[i]]
        print('%-14s 묶음 %3d · 허용 밖 변경 %d · 문제 %d' % (f, len(runs), len(diff), len(bad)))
        for b in bad[:8]: print('   ', b)
        if diff: print('    허용 밖 첫 자리', [hex(x) for x in diff[:8]])
        ok &= not diff and not bad
    print('✅통과' if ok else '⛔실패')
    return ok


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'work', 'build'))
