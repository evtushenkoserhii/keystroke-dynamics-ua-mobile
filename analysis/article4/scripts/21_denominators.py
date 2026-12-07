"""Доопрацювання за рецензією, п. 3: усі знаменники умов в одній таблиці.

Рівні: увесь набір (сесії транскрипції з умовою) → аналізний набір (81 запис × 3 умови,
перша сесія кожної умови) → виміряне положення (нахил < 10° – пласко) → виміряна
нерухомість (частка рухомих відліків гіроскопа < 0,10).
"""
import numpy as np, pandas as pd
from common import *
from m1lib import record_sessions

pr, s = load(); rec = pr['records']
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id')
t = transcription(s)
sess = record_sessions(pr, s)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
an = pd.Series({sess[(r, c)]: c for r in recs for c in 'ABC'})

def describe(ids, cond):
    ids = pd.Index(ids)
    tilt = S.S_tilt.reindex(ids); maf = s.motion_active_fraction.reindex(ids)
    return dict(умова=cond, сесій=len(ids),
                з_нахилом=int(tilt.notna().sum()), пласко=int((tilt < 10).sum()),
                з_гіроскопом=int(maf.notna().sum()), нерухомо=int((maf < 0.10).sum()))

rows = []
for c in 'ABC':
    rows.append(dict(рівень='усі сесії транскрипції набору', **describe(t.index[t.cond == c], c)))
for c in 'ABC':
    rows.append(dict(рівень='аналізний набір (81 запис)', **describe(an.index[an == c], c)))
T = pd.DataFrame(rows)
txt = ('Знаменники умов. «Пласко» – нахил < 10° за медіанним вектором прискорення; '
       '«нерухомо» – частка відліків гіроскопа з |ω| > 0,02 рад/с менше 0,10.\n\n'
       + T.to_string(index=False) + '\n\n'
       f'Записів в аналізі: {len(recs)}; людей: {len({rec[r]["person_id"] for r in recs})}; '
       f'сесій: {len(an)}\n')
(OUT / '21_denominators.txt').write_text(txt, encoding='utf-8', newline='\n')
print(txt)
