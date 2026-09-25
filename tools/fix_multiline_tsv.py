# -*- coding: utf-8 -*-
"""번역 TSV 의 «여러 줄 ko 칸»을 한 행으로 되붙인다 -> `my files/번역/**/*.tsv`

  python tools/fix_multiline_tsv.py [--write]

## 무슨 일이 있었나
번역자가 `"..."` 로 감싸 **줄바꿈이 든 번역문**을 넣은 행이 있다. TSV 를 줄 단위로
읽는 우리 도구는 그 뒷줄을 «탭이 없는 별도 행»으로 보고 버렸다.
→ `merge_tr` 이 그 행을 «빈 번역»으로 세어 127칸이 비어 있었다.

## 되붙이는 규칙
탭이 5개 미만인 줄은 **앞 행의 꼬리**다. 이어 붙이되 줄바꿈은 `<0D>`(게임 개행)로
바꾸고, ko 칸을 감싼 큰따옴표는 벗긴다.
⚠️백업은 `my files/번역.bak2/` 에 남긴다.
"""
import io, os, sys, glob, shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

BAK = os.path.join(ROOT, 'my files', '번역.bak2')


def main():
    write = '--write' in sys.argv
    total = 0
    for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
        lines = io.open(p, encoding='utf-8').read().split('\n')
        out, n = [], 0
        for l in lines:
            l = l.rstrip('\r')
            if out and l.count('\t') < 5 and l.strip():
                out[-1] = out[-1] + '<0D>' + l
                n += 1
            else:
                out.append(l)
        if not n:
            continue
        # ko 칸 큰따옴표 벗기기
        fixed = [out[0]]
        for l in out[1:]:
            if l.count('\t') >= 5:
                c = l.split('\t')
                ko = '\t'.join(c[5:])
                if ko.startswith('"') and ko.endswith('"') and len(ko) >= 2:
                    ko = ko[1:-1]
                l = '\t'.join(c[:5] + [ko])
            fixed.append(l)
        total += n
        print('%-32s %d행 되붙임' % (os.path.basename(p), n))
        if write:
            rel = os.path.relpath(p, M.SRC)
            b = os.path.join(BAK, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            if not os.path.exists(b):
                shutil.copy2(p, b)
            io.open(p, 'w', encoding='utf-8', newline='\r\n').write('\n'.join(fixed))
    print('\n합계 %d행 %s' % (total, '되붙였다 (원본 -> my files/번역.bak2/)' if write else '— 고치려면 --write'))


if __name__ == '__main__':
    main()
