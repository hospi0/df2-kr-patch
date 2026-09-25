# -*- coding: utf-8 -*-
"""추출기가 놓친 **UI 문자열**을 코퍼스에 손으로 더한다 -> `work/extra.json`

  python tools/extra_ui.py

## 왜 손으로 넣나
`scan_missing.py` 는 «일본어 3연속»을 요구한다. 그래서 `君主`·`兵士`·`決定`·`太守`
같은 **두 글자 UI 라벨**과 `%2d/45個` 처럼 서식이 섞인 짧은 항목이 통째로 빠졌다.
이 항목들은 실기 화면에 **늘 떠 있는 라벨**이라 우선순위가 높다.

빠진 채로 두면 그냥 일본어로 남는 게 아니다 — 한글이 그 한자 칸을 덮으면
`兵士`가 `兵엎`으로 **깨져 보인다** → [[feedback_reserve_fnt_slots_of_untranslated]]

## 쓰는 법
`ITEMS` 에 **(파일, 시작 오프셋)** 만 적으면 원본에서 종단자(`0x00`)까지 읽어
`ja` 와 `max` 를 스스로 구한다. ⚠️오프셋은 «글자 시작»이어야 한다
→ [[feedback_regex_string_start_backtrace]]
"""
import io, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
JP = os.path.join(ROOT, 'work', 'jp')
OUT = os.path.join(ROOT, 'work', 'extra.json')

# (파일, 시작 오프셋) — 실기 스샷에서 깨져 보인 라벨 + 그 이웃
ITEMS = [
    # 필드 화면 성 정보창 (TA_MAIN 사본 — NAI_MAIN 사본 두 개만 번역돼 있었다)
    ('/TA_MAIN.BIN', 41032),      # 兵士  %3d/%-3d
    ('/TA_MAIN.BIN', 35300),      # 君主          (사단편성 우측)
    ('/TA_MAIN.BIN', 42880),      # 予備兵士 %3d/%-3d人   (징병)
    ('/TA_MAIN.BIN', 42716),      # 左:－  右:＋  START:決定  B:キャンセル
    ('/TA_MAIN.BIN', 44032),      # 決定
    ('/TA_MAIN.BIN', 44040),      # はずす
    ('/TA_MAIN.BIN', 49204),      # 残り0人
    ('/TA_MAIN.BIN', 57092),      # 出陣 + 전각공백 (고정폭 한 칸)
    # 내정 화면
    ('/NAI_MAIN.BIN', 17380),     # 太守
    ('/NAI_MAIN.BIN', 3436),      # は　い       (축성 확인창 — いいえ 만 번역돼 있었다)
    ('/NAI_MAIN.BIN', 32848),     # %3d人
    ('/NAI_MAIN.BIN', 32856),     # %2d/58個
    ('/NAI_MAIN.BIN', 32868),     # %2d/45個
    ('/NAI_MAIN.BIN', 32880),     # %4d人
    ('/NAI_MAIN.BIN', 32888),     # %4d回
    # ── 추출기가 «시작점»을 잘못 잡아 앞에 코드 바이트가 붙은 것들
    #    (그 항목은 검사에서 떨어져 통째로 미번역으로 남아 있었다)
    ('/NAI_MAIN.BIN', 31904),     # %s所属
    ('/NAI_MAIN.BIN', 97880),     # ダミー
    ('/SPE_MAIN.BIN', 78260),     # ダミー
    ('/TA_MAIN.BIN', 39532),      # 兵種一覧
    ('/TA_MAIN.BIN', 49804),      # 捕虜選択
    ('/TA_MAIN.BIN', 73272),      # 　城の太守をお選びください。
    ('/TA_MAIN.BIN', 115284),     # 紅い森の党
    # ── 아예 안 잡힌 안내문
    ('/TA_MAIN.BIN', 70568),      # 　重要捕虜は%sと一緒に|連れていきます。
    ('/TA_MAIN.BIN', 72620),      # 　空城になるので捕虜は全員連れて行きます。
    ('/TA_MAIN.BIN', 77732),      # 　%s師団が|洞窟に突入します！　よろしいですか？
    ('/TA_MAIN.BIN', 78112),      # 全員が入城することができません。|入城する武将を選択してください。
    ('/NAI_MAIN.BIN', 50504),     # 　私は、４８５年型タイプＡです。
    ('/SPE_MAIN.BIN', 17000),
    ('/0.BIN', 21204),            # %ld.%-12s  Lv:00  城:00  %02d/%02d %02d:%02d
    # ── 전투 「작전선택」 오른쪽 메뉴 (12 B 슬롯 5개) — 뒤 두 칸만 빠져 있었다
    #    117172 退却 / 117184 武将技 / 117196 全体命令 은 이미 잡혀 있다
    ('/BTL_MAIN.BIN', 117208),    # 　第２戦列
    ('/BTL_MAIN.BIN', 117220),    # 　第１戦列
    ('/NAI_MAIN.BIN', 37008),     # 　%sが退院しました
    ('/NAI_MAIN.BIN', 43584),     # 　現在%sを研究中です。|…     # 　でっかい花火をあげてやるぜ！
]


def scan(path, off):
    """★종단자는 `0x00` **또는 `0x15`** 다 — 대사류는 `0x15` 로 끝난다."""
    d = open(path, 'rb').read()
    i, out = off, []
    while i < len(d) and d[i] not in (0x00, 0x15):
        b = d[i]
        if (0x81 <= b <= 0x9F or 0xE0 <= b <= 0xEF) and i + 1 < len(d):
            out.append(d[i:i + 2].decode('cp932')); i += 2
        elif b in (0x0A, 0x0D):
            out.append('|'); i += 1
        else:
            out.append(chr(b)); i += 1
    return ''.join(out), i - off


def main():
    rows = []
    for f, off in ITEMS:
        ja, mx = scan(os.path.join(JP, f.lstrip('/')), off)
        rows.append({'file': f, 'off': off, 'max': mx, 'ja': ja})
        print('%-16s @%-7d max %-3d %s' % (f, off, mx, ja))
    json.dump(rows, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n%d개 -> %s' % (len(rows), OUT))


if __name__ == '__main__':
    main()
