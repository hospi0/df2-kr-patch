# -*- coding: utf-8 -*-
"""추출 산출물의 `ja` 에 **`0x0D` 를 되살린다** (`work/exe_*.json`)

  python tools/fix_cr.py [--write]

## 왜
실행 파일 문자열의 `0x0D` 는 **줄바꿈이자 메뉴 라벨 구분자**다.
  `城命令\\r師団命令\\r終了` · `　%sが\\r%dレベルアップしました。`
그런데 추출기가 `\\r` 을 «지워서» 넣어 두는 바람에
  · 번역문에 구분자가 없어 **메뉴 라벨이 한 덩어리로 붙어 화면이 깨졌고**(실기 확인)
  · 「줄 수」 검사가 원문을 1줄로 보게 됐다.
⇒ 원본 바이트에서 다시 디코드해 `0x0D` 를 `|` 로 넣는다.

★안전장치: **`|` 를 지운 결과가 기존 `ja` 와 같을 때만** 바꾼다.
  다르면 추출 자체가 어긋난 것이므로 손대지 않고 알린다.
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
JP = os.path.join(ROOT, 'work', 'jp')
NL = '|'


def dec(raw):
    """원본 바이트 -> 표시 문자열 (`0x0D` 는 `|`, 종단 `0x00` 에서 멈춘다)"""
    out = []
    i, n = 0, len(raw)
    while i < n:
        b = raw[i]
        if b == 0:
            break
        if b == 0x0D:
            out.append(NL); i += 1
        elif (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF) and i + 1 < n:
            try:
                out.append(raw[i:i + 2].decode('cp932'))
            except Exception:
                out.append('�')
            i += 2
        else:
            out.append(chr(b)); i += 1
    return ''.join(out)


def main():
    write = '--write' in sys.argv
    buf = {}
    tot = fixed = skip = 0
    for name in ('exe_msg.json', 'exe_text.json'):
        p = os.path.join(ROOT, 'work', name)
        rows = json.load(io.open(p, encoding='utf-8'))
        for r in rows:
            f = r['file']
            if f not in buf:
                buf[f] = open(os.path.join(JP, f.lstrip('/')), 'rb').read()
            raw = buf[f][r['off']:r['off'] + r['max']]
            if 0x0D not in raw:
                continue
            tot += 1
            t = dec(raw)
            if t.replace(NL, '') != r['ja']:
                skip += 1
                if skip <= 5:
                    print('   ⚠️건너뜀 %s@%d\n      기존 %r\n      새것 %r'
                          % (f, r['off'], r['ja'][:40], t[:40]))
                continue
            r['ja'] = t
            fixed += 1
        if write:
            json.dump(rows, io.open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('0x0D 있는 항목 %d -> 되살림 %d / 건너뜀 %d%s'
          % (tot, fixed, skip, '' if write else '  (미리보기 — --write 로 반영)'))


if __name__ == '__main__':
    main()
