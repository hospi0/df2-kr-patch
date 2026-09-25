# -*- coding: utf-8 -*-
"""인물·지명 표기를 **정본으로 통일**한다 -> `my files/번역/**/*.tsv`

  python tools/unify.py            # 미리보기
  python tools/unify.py --write    # 반영

## 왜
번역표(`tr_names.py`)는 일관적인데 **대사 본문**에서 표기가 흔들렸다.
  `간가스`(108) / `바르츠`(32) / `크리프트`(28) / `에베르스`·`에베루스` …
★[[feedback_reuse_existing_work]] 용어는 **코퍼스 전체에 소급 적용**해야 한다.

## 찾은 방법
원문(`DF.BIN` 가타카나)이 든 대사에서 «정본 표기가 없는» 행을 골라,
그 번역문의 한글 낱말 중 **정본과 글자가 대부분 겹치고 길이가 비슷한 것**을 후보로 모았다.

⚠️치환은 **긴 것부터** 한다(`에베르스의` 가 `에베르스` 보다 먼저).
⚠️여기 없는 표기가 또 나올 수 있으니, 반영 뒤 검출을 다시 돌려 확인할 것.
"""
import io, os, sys, glob, collections

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(ROOT, 'my files', '번역')

# 변형 -> 정본
FIX = {
    '간가스': '강가스',
    '바르츠': '바츠',
    '크리프트': '클리프트',
    '에베르스': '에벨스', '에베루스': '에벨스',
    '킨셀라': '킨세라',
    '틸리스': '티리스',
    '츠바키': '쓰바키',
    '네일라': '네이라',
    '그랑델': '그란델',
    '비욜른': '비요른',
    '플레스트': '프레스트', '프레스토': '프레스트',
    '슈우란': '슈란',
    '주셉페': '주세페',
    '로헤임': '로하임',
    '페이퐁': '페이폰',
    '미츠히데': '미쓰히데',
    '벨리즈': '베리즈',
    '도그루': '도굴',
    '에드왈': '에드와르',
    '올보': '오르보',
    '드랄': '도랄',
    '굼호': '검・호',
    '기디언': '기데온',
    # ★반각 55칸에 맞추려고 음차를 고른 셋 (원문에 더 가깝기도 하다)
    '라일라': '라이라',      # ライラ
    '릴리': '리리',          # リリ
    '카를': '카루',          # カール
}


def apply(s):
    for a in sorted(FIX, key=len, reverse=True):
        s = s.replace(a, FIX[a])
    return s


def main():
    write = '--write' in sys.argv
    stat = collections.Counter()
    show = []
    for p in sorted(glob.glob(os.path.join(SRC, '**', '*.tsv'), recursive=True)):
        lines = list(io.open(p, encoding='utf-8'))
        out, hit = [lines[0]], False
        for l in lines[1:]:
            c = (l.rstrip('\r\n').split('\t') + [''] * 6)[:6]
            if c[0] and c[5]:
                n = apply(c[5])
                if n != c[5]:
                    for a in FIX:
                        if a in c[5]:
                            stat[a] += c[5].count(a)
                    if len(show) < 8:
                        show.append((c[0], c[5][:40], n[:40]))
                    c[5] = n; hit = True
                    out.append('\t'.join(c) + '\n'); continue
            out.append(l)
        if write and hit:
            io.open(p, 'w', encoding='utf-8', newline='\r\n').writelines(out)
    print('통일한 표기 %d종 / %d회' % (len(stat), sum(stat.values())))
    for a, n in stat.most_common(12):
        print('   %-8s -> %-8s %4d회' % (a, FIX[a], n))
    for i, a, b in show[:5]:
        print('   %-22s %s  ->  %s' % (i, a, b))
    print('\n%s' % ('★반영했다' if write else '미리보기 — 반영하려면 --write'))


if __name__ == '__main__':
    main()
