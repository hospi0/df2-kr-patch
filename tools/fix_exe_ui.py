# -*- coding: utf-8 -*-
"""`exe_ui.tsv` 의 **첫 글자가 깨진** 행을 복구한다

  python tools/fix_exe_ui.py           # 검사만
  python tools/fix_exe_ui.py --write   # 반영

## 증상
`add_tr.py` 로 새로 넣은 행 중 37개가 **번역문 맨 앞 1~2자를 잃은 채** 저장돼 있었다.
`함께`→`Í께` · `토파즈`→`²파즈` · `마음`→`»음` 처럼 **앞 UTF-8 바이트만 잘려** 나갔다.
전 백업본(bak~bak5)에 똑같이 들어 있으니 **처음 기록될 때부터** 깨진 것이다.

★검사기가 「⛔폰트에 없는 글자」로 걸러 **빌드에 안 들어갔다** — 그래서 실기에선
  「크래시」가 아니라 **그 UI 만 일본어로 남는» 조용한 누락**으로 나타난다.
  → [[feedback_recovered_entries_never_translated]]

⚠️예산은 «한글·전각 2 B / 반각 1 B». 고정폭 칸이라도 `insert.py` 가 알아서 채우므로
  `max` 이하이기만 하면 된다.
"""
import io, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TSV = os.path.join(ROOT, 'my files', '번역', 'exe_ui.tsv')
TAB, NL = chr(9), chr(10)

FIX = {
    ('/BTL_MAIN.BIN', 117022): '기동성이 상승한다',
    ('/BTL_MAIN.BIN', 37745): '적 명중률이 반감',
    ('/BTL_MAIN.BIN', 37857): '무장 공격력을 강화',
    ('/BTL_MAIN.BIN', 37965): '적병사를 휩쓸어낸다',
    ('/BTL_MAIN.BIN', 38293): '아군으로 회유한다',
    ('/NAI_MAIN.BIN', 99657): '위임: 축성 실행을 전부 맡김',
    ('/TA_MAIN.BIN', 100157): '함께 싸워주지 않겠나?',
    ('/TA_MAIN.BIN', 100991): '제 힘을 써 주십시오.',
    ('/TA_MAIN.BIN', 101147): '동료가 될 테니 사이좋게 지내자',
    ('/TA_MAIN.BIN', 101287): '당연한 일이죠.',
    ('/TA_MAIN.BIN', 101887): '힘이 되겠다',
    ('/TA_MAIN.BIN', 101991): '물론이지, 협력할게.',
    ('/TA_MAIN.BIN', 102049): '협력하자.',
    ('/TA_MAIN.BIN', 102799): '잘 몰라서, 믿을 수가 없어요.',
    ('/TA_MAIN.BIN', 103093): '지금은 싸울 마음이 없어.',
    ('/TA_MAIN.BIN', 103171): '칸스케 님과는 안 맞소.',
    ('/TA_MAIN.BIN', 103569): '안 된다니까요.',
    ('/TA_MAIN.BIN', 103769): '당장 꺼져라!',
    ('/TA_MAIN.BIN', 103921): '날 잡으러 온 거잖아.',
    ('/TA_MAIN.BIN', 104095): '싸울 생각은 없어.',
    ('/TA_MAIN.BIN', 104557): '돌아갈 생각은 없습니다',
    ('/TA_MAIN.BIN', 104597): '토파즈 따위에 갈까 보냐!',
    ('/TA_MAIN.BIN', 105775): '기다릴게.',
    ('/TA_MAIN.BIN', 105821): '마음 바뀌면 알려줘.',
    ('/TA_MAIN.BIN', 97360): '좋은 조건이지?',
    ('/TA_MAIN.BIN', 97499): '함께 싸우지않겠소?',
    ('/TA_MAIN.BIN', 97671): '동료 되지 않을래?',
    ('/TA_MAIN.BIN', 98257): '환영할 테니 같이 가지 않을래?',
    ('/TA_MAIN.BIN', 98759): '힘을 빌려주십시오.',
    ('/TA_MAIN.BIN', 99007): '저와 함께 싸워주시지 않겠어요?',
    ('/TA_MAIN.BIN', 99107): '나쁘게 대하진 않아.',
    ('/TA_MAIN.BIN', 99251): '나랑 전설을 연구할래?',
    ('/TA_MAIN.BIN', 99329): '카에데 님 신랑감 찾아볼래?',
    ('/TA_MAIN.BIN', 99591): '나와 함께 가요.',
}


def nbytes(s):
    return sum(1 if c.isascii() else 2 for c in s)


def main():
    write = '--write' in sys.argv
    lines = io.open(TSV, encoding='utf-8').read().split(NL)
    out, hit, over = [lines[0]], 0, 0
    used = set()
    for ln in lines[1:]:
        c = ln.split(TAB)
        if len(c) < 6:
            out.append(ln); continue
        key = (c[1], int(c[2]))
        if key in FIX:
            new = FIX[key]
            if nbytes(new) > int(c[3]):
                print('★예산초과 %s@%s  %dB > %sB  %s'
                      % (c[1], c[2], nbytes(new), c[3], new)); over += 1
            print('%-14s@%-7s %-28r -> %r' % (c[1], c[2], c[5], new))
            c[5] = new; ln = TAB.join(c); hit += 1; used.add(key)
        out.append(ln)
    miss = set(FIX) - used
    if miss:
        print('⚠️못 찾은 자리:', sorted(miss))
    print('\n%d행 / 예산초과 %d건' % (hit, over))
    if write and not over:
        io.open(TSV, 'w', encoding='utf-8', newline='').write(NL.join(out))
        print('반영 완료')
    elif write:
        print('⛔예산초과가 있어 반영하지 않았다')


if __name__ == '__main__':
    main()
