# -*- coding: utf-8 -*-
"""고유명사 표기를 하나로 통일한다 -> `my files/번역/**/*.tsv`

  python tools/unify_names.py            # 미리보기
  python tools/unify_names.py --write    # 실제로 고친다 (원본 -> `my files/번역.bak3/`)

## ★치환은 «원문 대조»를 걸고 한다
`바리`·`올보` 같은 짧은 표기는 보통 낱말에 우연히 들어 있을 수 있다. 그래서
**그 행의 원문(ja)에 해당 가타카나가 있을 때만** 바꾼다 (`GUARD`).

## ⛔건드리면 안 되는 «일부러 틀린 대사»
| 원문 | 번역 | 왜 |
|---|---|---|
| `八戦士` ↔ `八剣士` | 팔전사 ↔ 팔검사 | 등장인물이 «잘못 말한 것»을 다른 인물이 바로잡는 대사다 |
| `ちりす` ↔ `ティリス` | 치리스 ↔ 티리스 | 칸스케가 이름을 틀리게 부르는 대사다 |
| `魔貴族` | 마귀족 | `魔族`(마족)과 **다른 낱말**이다 |
| `ツノドグル` | 뿔도굴 | 몬스터 병종명. `ドグル`=도굴 규칙과 이미 일치 |

## 결정 (2026-08-24 사용자)
* `ドグル` → **도굴**
* 복합 고유명사는 **붙여쓰기** (`문팰리스`, `드래곤포스`) — 전각 고정폭이라 공백이 한 칸을 먹는다
* `エドワール` → **에두아르**
"""
import io, os, re, sys, glob, shutil, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M

BAK = os.path.join(ROOT, 'my files', '번역.bak3')

# (틀린 표기, 바른 표기, 원문에 있어야 하는 것)
RULES = [
    ('엘버스',        '에벨스',      'エーベルス'),
    ('에베루스',      '에벨스',      'エーベルス'),
    ('도구르',        '도굴',        'ドグル'),
    ('도그루',        '도굴',        'ドグル'),
    ('레젠드라',      '레전드라',    'レジェンドラ'),
    ('하일랜드',      '하이랜드',    'ハイランド'),
    ('보잭',          '보자크',      'ボザック'),
    ('마둘크',        '마두르크',    'マドゥルク'),
    ('마드루크',      '마두르크',    'マドゥルク'),
    ('판달리아',      '판다리아',    'ファンダリア'),
    ('트라드노아',    '트래드노아',  'トラッドノア'),
    ('라일라',        '라이라',      'ライラ'),
    ('크리프트',      '클리프트',    'クリフト'),
    ('에드와르',      '에두아르',    'エドワール'),
    ('에드워드',      '에두아르',    'エドワール'),
    ('비스테크',      '비스텍',      'ビステック'),
    ('키쿄우',        '키쿄',        'キキョウ'),
    ('밀루르',        '밀루',        'ミルル'),
    ('바리',          '발리',        'バーリー'),
    ('바르츠',        '바츠',        'バーツ'),
    ('간가스',        '강가스',      'ガンガス'),
    ('그랜델',        '그란델',      'グランデル'),
    ('올보',          '오르보',      'オルヴォ'),
    ('프레스토',      '프레스트',    'フレスト'),
    ('문 팰리스',     '문팰리스',    'ムーンパレス'),
    ('드래곤 포스',   '드래곤포스',  'ドラゴンフォース'),
    ('재의 술사',     '잿빛 술사',   '灰の術士'),
    ('붉은 무희',     '붉은 춤꾼',   '赤の踊り手'),
    ('도굴가 자랑',   '도굴이 자랑', 'ドグルが誇る'),
    # ── 2차: 이름표(`DF.BIN`·`CASTLE.BIN`)와 어긋나 있던 것 (`tools/check_roster.py`)
    ('홀벡',          '홀베크',      'ホルベック'),
    ('칼',            '카루',        'カール'),
    ('콜라덴',        '코라덴',      'コラーデン'),
    ('검・호',        '그무호',      'グム・ホー'),
    ('동 방패',       '구리 방패',   '銅の盾'),
    ('바람활',        '바람의 활',   '風の弓'),
]


def main():
    write = '--write' in sys.argv
    cor = M.corpus()
    stat = collections.Counter()
    over = []
    for p in sorted(glob.glob(os.path.join(M.SRC, '**', '*.tsv'), recursive=True)):
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if not c[0] or not c[5] or c[0] not in cor:
                out.append(l); continue
            ja, budget, mode = cor[c[0]]
            ko = c[5]
            for bad, good, guard in RULES:
                if bad in ko and guard in ja:
                    ko = ko.replace(bad, good)
                    stat[bad] += 1
            if ko == c[5]:
                out.append(l); continue
            hit = True
            e = M.check(c[0], ja, ko, budget, mode)
            if e:
                over.append((c[0], '; '.join(e), ko))
            c[5] = ko
            out.append('\t'.join(c) + '\n')
        if write and hit:
            rel = os.path.relpath(p, M.SRC)
            b = os.path.join(BAK, rel)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            if not os.path.exists(b):
                shutil.copy2(p, b)
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)

    for bad, good, _ in RULES:
        if stat[bad]:
            print('  %-12s -> %-12s %d곳' % (bad, good, stat[bad]))
    print('\n합계 %d곳 %s' % (sum(stat.values()),
                            '고쳤다 (원본 -> my files/번역.bak3/)' if write else '— 고치려면 --write'))
    if over:
        print('\n⚠️치환 뒤 예산·창을 넘은 행 %d개' % len(over))
        for i, why, ko in over[:30]:
            print('   ✗ %-24s %s | %s' % (i, why, ko[:50]))


if __name__ == '__main__':
    main()
