# -*- coding: utf-8 -*-
"""이름표(`DF.BIN`)·지명표(`CASTLE.BIN`) 표기가 «대사»와 어긋나는지 본다

  python tools/check_roster.py

## 원리
표의 원문(가타카나)을 그대로 대사 원문에서 찾아, 그 대사들이 쓰는 한글 표기를 모은다.
표의 표기가 «대사에서 한 번도 안 쓰이면» 어긋난 것이다.
⚠️조사가 붙으므로 «표 표기로 시작하는 한글 덩어리»가 있으면 일치로 본다.
"""
import collections, io, json, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_tr as M
import tr_names, tr_castle

CTRL = re.compile(r'<[0-9A-F]{2}>')
HAN = re.compile(r'[가-힣]{2,}')


def main():
    tab = json.load(io.open(os.path.join(ROOT, 'work', 'table_text.json'), encoding='utf-8'))
    cor = M.corpus()
    kr = json.load(io.open(os.path.join(ROOT, 'work', 'kr_text.json'), encoding='utf-8'))
    # 대사(EVE/실행파일)만 — 표 자신은 뺀다
    lines = []
    for i, ko in kr.items():
        ja = cor.get(i, ('',))[0]
        if not ja or i.startswith(('/DF.BIN', '/CASTLE.BIN', '/JOB.BIN', '/ITEM.BIN',
                                   '/MAGIC.BIN', '/HEISYU.BIN')):
            continue
        lines.append((ja, CTRL.sub(' ', ko)))

    import tr_job, tr_magic, tr_item
    for f, field, src, lab in (('/DF.BIN', 'name', tr_names.NAMES, '인명'),
                               ('/CASTLE.BIN', 'name', tr_castle.CASTLES, '지명'),
                               ('/JOB.BIN', 'name', getattr(tr_job, 'JOB', {}), '병종'),
                               ('/MAGIC.BIN', 'name', getattr(tr_magic, 'NAMES', {}), '마법'),
                               ('/ITEM.BIN', 'name', getattr(tr_item, 'NAMES', {}), '아이템')):
        rows = [r for r in tab if r['file'] == f and r['field'] == field]
        print('==== %s %d개' % (lab, len(rows)))
        for r in rows:
            ja, rec = r['ja'], r['rec']
            ko = src.get(rec, '')
            if not ko or len(ja) < 2:
                continue
            key = re.sub(r'(마을|성|왕국|제국|국)$', '', ko) or ko
            if len(key) < 2:
                continue
            hits = [k for j, k in lines if ja in j]
            if len(hits) < 2:
                continue
            # ★표는 고정폭이라 «공백을 뺀» 형태로 견준다 (`기병의두루마리` ↔ `기병의 두루마리`)
            if any(key in k.replace(' ', '') for k in hits):
                continue
            c = collections.Counter()
            for k in hits:
                for w in HAN.findall(k):
                    c[w] += 1
            mine = sum(v for w, v in c.items() if w.startswith(key))
            if mine == 0:
                near = [w for w, v in c.most_common(40)
                        if v >= 2 and abs(len(w) - len(key)) <= 2 and w[0] != key[0]]
                print('  ⚠️%-4d %-10s %-10s 대사 %3d행에 표 표기 0회 | 후보 %s'
                      % (rec, ja, ko, len(hits), ' '.join(near[:5]) or '-'))


if __name__ == '__main__':
    main()
