# -*- coding: utf-8 -*-
"""전투 대사(`BT_MSG.BIN`)가 **창을 넘는** 줄을 다듬는다

  python tools/fix_btmsg_width.py           # 검사만
  python tools/fix_btmsg_width.py --write   # `my files/번역/02_*.tsv` 에 반영

## 천장 = **240 px (전각 20칸)** — 원문 실측
전 원문 3,566행의 줄 폭을 재니 **최대가 정확히 240 px** 이었다(240 이 39행, 그 위 0행).
⇒ 전투 대사창의 진짜 상한이다. → [[feedback_screen_limits_measure_not_derive]]

★평문 SJIS 라 **반각(ASCII)이 6 px, 전각이 12 px** 다(`.EVE` 와 달리 반각을 쓸 수 있다).
  그래서 「마침표·물음표를 반각으로」·「부호 뒤 공백 삭제」가 **각각 6 px** 를 번다.

⚠️바이트 예산(`max`)도 함께 지켜야 한다 — 한글 2 B, 반각 1 B.
"""
import io, glob, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
LIMIT = 240
TAB, NL = chr(9), chr(10)

# (파일, 오프셋) -> 새 번역
FIX = {
    ('/BT_MSG.BIN', 2240): '레전드라의 백성을 지키려 나는 싸운다！',
    ('/BT_MSG.BIN', 8480): '나는 사무라이. 혼자라도 물러서지 않아！',
    ('/BT_MSG.BIN', 23488): '제게 거역하는 어리석음을 아시겠어요？',
    ('/BT_MSG.BIN', 59968): '가라！　몰살시켜라！　살려 보내지 마라！',
    ('/BT_MSG.BIN', 65536): '여긴 전장…나는 싸움을 찾아 여기 왔다.',
    ('/BT_MSG.BIN', 67584): '남편의 넋을 위로하고자 나는 싸운다！',
    ('/BT_MSG.BIN', 78592): '일기토는 내가 가장 자신 있는 싸움이니라.',
    ('/BT_MSG.BIN', 106496): '전투라는 슬픈 운명을 짊어지고 말았군요…',
    ('/BT_MSG.BIN', 125600): '무리는 금물이다. 돌아가 밥이나 먹자꾸나.',
    ('/BT_MSG.BIN', 141984): '물러날 때다. 목숨 걸 싸움이 아니다.',
    ('/BT_MSG.BIN', 145792): '저답지 않게… 그야말로 방심이었어요.',
    ('/BT_MSG.BIN', 176512): '칸스케… 대식 대결, 끝장 보고 싶었건만…',
    ('/BT_MSG.BIN', 181184): '당연하다. 나에게 반항하다니 언어도단!',
    ('/BT_MSG.BIN', 212992): '나를 거스른 어리석음, 뼈저리게 느껴라!',
    ('/BT_MSG.BIN', 213088): '나를 거스른 어리석음, 뼈저리게 느껴라!',
    ('/BT_MSG.BIN', 213184): '나를 거스른 어리석음, 뼈저리게 느껴라!',
    ('/BT_MSG.BIN', 213280): '나를 거스른 어리석음, 뼈저리게 느껴라!',
    ('/BT_MSG.BIN', 221664): '…도망쳐라. 그게 현명한 선택이다.',
    ('/BT_MSG.BIN', 228096): '이참에 직접 네놈을 베고 훈장을 받겠다!',
    ('/BT_MSG.BIN', 252576): '달링이 기다리니 오늘은 돌아갈게요.',
    ('/BT_MSG.BIN', 253952): '내 마력이 얼마나 무서운지 맛보아라.',
    ('/BT_MSG.BIN', 254144): '네놈이냐? 나와 싸울 어리석은 놈은…',
    ('/BT_MSG.BIN', 270336): '어머, 저를 이길 수 있다고 생각해요?',
    ('/BT_MSG.BIN', 271104): '이길 수 있다고 생각해요? 저・한・테…?',
    ('/BT_MSG.BIN', 287584): '이건 안 되겠어, 물러나야지, 물러나야지…',
    ('/BT_MSG.BIN', 301152): '그대 실력으로는 나를 쓰러뜨릴 수 없다.',
    ('/BT_MSG.BIN', 306016): '지금은 별의 흐름이 나쁘다. 그만두지.',
    ('/BT_MSG.BIN', 307872): '전장에 떨어지는 눈물…어찌 이리 짠가!',
    ('/BT_MSG.BIN', 311968): '지금은 흐름이 적에게 있다. 퇴각이다.',
    ('/BT_MSG.BIN', 337920): '매가 서면 조는 듯, 범이 걸으면 병든 듯',
    ('/BT_MSG.BIN', 338016): '하늘이 알고 땅이 알고 그대와 내가 안다,',
    ('/BT_MSG.BIN', 338112): '하늘이 알고 땅이 알고 그대와 내가 안다,',
    ('/BT_MSG.BIN', 338400): '나아가되 앞서지 않고, 물러나되 감히',
    ('/BT_MSG.BIN', 338496): '병법은 서툴러도 신속함을 귀히 여긴다!',
    ('/BT_MSG.BIN', 338880): '오는 것을 막을 수 없고 가는 것을 멈출 수',
    # ── `BT_MSGW.BIN` 은 **다른 창**이다 — 원문 최대가 204 px 뿐이다
    ('/BT_MSGW.BIN', 2528): '레전드라의 전부를 이 손으로 지킨다',
    ('/BT_MSGW.BIN', 14816): '성스러운 빛이여, 내게 힘을…',
}

# 파일마다 창이 다르다 — 원문 실측 최대값
CAP = {'/BT_MSG.BIN': 240, '/BT_MSGW.BIN': 204}


def width(s):
    return sum(6 if c.isascii() else 12 for c in s)


def nbytes(s):
    return sum(1 if c.isascii() else 2 for c in s)


def main():
    write = '--write' in sys.argv
    used, over = set(), 0
    for p in sorted(glob.glob(os.path.join(ROOT, 'my files', '번역', '02_*.tsv'))):
        lines = io.open(p, encoding='utf-8').read().split(NL)
        out, hit = [lines[0]], 0
        for ln in lines[1:]:
            c = ln.split(TAB)
            if len(c) < 6:
                out.append(ln); continue
            key = (c[1], int(c[2]))
            if key in FIX:
                c[5] = FIX[key]; used.add(key); hit += 1
                ln = TAB.join(c)
            if c[5].strip():
                for seg in c[5].split('|'):
                    if width(seg) > CAP.get(c[1], LIMIT):
                        over += 1
                        print('★넘침 %-14s@%-7s %3dpx %s' % (c[1], c[2], width(seg), seg))
                if nbytes(c[5]) > int(c[3]):
                    over += 1
                    print('★예산초과 %-12s@%-7s %dB > %sB  %s'
                          % (c[1], c[2], nbytes(c[5]), c[3], c[5]))
            out.append(ln)
        if write and hit:
            io.open(p, 'w', encoding='utf-8', newline='').write(NL.join(out))
            print('%s  %d행 반영' % (os.path.basename(p), hit))
    miss = set(FIX) - used
    if miss:
        print('⚠️못 찾은 자리:', sorted(miss))
    print('\n남은 문제 %d건 / 천장 %d px' % (over, LIMIT))


if __name__ == '__main__':
    main()
