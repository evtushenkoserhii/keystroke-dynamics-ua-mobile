"""Зсуви часових показників між умовами в межах запису та градієнт научіння за кроком.

Перевіряє очікування plan4.md §5.3 («зсув медіани утримання близько 25 мс»,
узяте з пілота). Беруться лише літерні клавіші, паузи понад 2 с виключено.
Одна сесія на запис і умову. Інтервали – бутстреп за людьми (один запис людини
обирається випадково, щоб люди з двома апаратами не важили вдвічі).
"""
import numpy as np, pandas as pd
from common import *

pr, s = load(); t = transcription(s).copy()
ks = pd.read_csv(DS / 'data/features/keystrokes.csv.gz'); dg = pd.read_csv(DS / 'data/features/digraphs.csv.gz')
ks = ks[ks.key_class == 'LETTER']
dg = dg[~dg.long_pause & (dg.key_class_1 == 'LETTER') & (dg.key_class_2 == 'LETTER')]
t['hold'] = ks.groupby('session_id').hold_ms.median().reindex(t.index)
t['dd'] = dg.groupby('session_id').dd_ms.median().reindex(t.index)
P = pd.read_csv(DS / 'data/participants.csv').set_index('participant_id')
w = t.reset_index().groupby(['participant_id', 'cond']).first().reset_index()
piv = lambda c: w.pivot(index='participant_id', columns='cond', values=c)
H, D, M = piv('hold'), piv('dd'), piv('motion_active_fraction')
person = pd.Series(H.index.map(P.person_id), index=H.index)
rng = np.random.default_rng(SEED)

def paired(X, a, b, mask):
    d = (X[a] - X[b])[mask].dropna(); rel = (X[a] / X[b] - 1)[mask].dropna()
    pp = person[d.index]; groups = {p: list(d.index[pp == p]) for p in pp.unique()}; keys = list(groups)
    bs = []
    for _ in range(2000):
        pick = [groups[k][rng.integers(len(groups[k]))] for k in rng.choice(keys, len(keys))]
        bs.append(np.median(d[pick]))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return len(d), len(keys), d.median(), lo, hi, 100 * rel.median()

allr = pd.Series(True, index=H.index)
still = (M['C'] < 0.10) & (M['A'] >= 0.20)
rows = [
    ('утримання, C - A, як вказано', H, 'C', 'A', allr),
    ('утримання, C - A, C виміряно нерухомо, A рухомо', H, 'C', 'A', still),
    ('утримання, C - A, C виміряно рухомо (>= 0,20)', H, 'C', 'A', M['C'] >= 0.20),
    ('утримання, B - A', H, 'B', 'A', allr),
    ('DD, C - A, як вказано', D, 'C', 'A', allr),
    ('DD, C - A, C виміряно нерухомо, A рухомо', D, 'C', 'A', still),
    ('DD, B - A', D, 'B', 'A', allr),
]
with open(OUT / '03_conditions_and_order.txt', 'w', encoding='utf-8', newline='\n') as f:
    print('Різниці медіан у межах запису (мс), 95 % інтервал бутстрепом за людьми\n', file=f)
    for name, X, a, b, m in rows:
        n, np_, med, lo, hi, rel = paired(X, a, b, m)
        print(f'{name:50s} записів {n:3d} людей {np_:3d}  {med:7.1f} [{lo:6.1f}; {hi:6.1f}]  відносно {rel:5.1f} %', file=f)
    print(f'\nміжсесійний розкид утримання за незмінної руки, |A - B|, медіана: {(H.A - H.B).abs().median():.1f} мс', file=f)
    print('\nМедіани за кроком послідовності (усі сесії транскрипції, мс):', file=f)
    print(t.groupby('guided_step')[['hold', 'dd']].median().round(1).to_string(), file=f)
    print('\nМедіани за кроком, лише умови A і B (без впливу умови C):', file=f)
    print(t[t.cond != 'C'].groupby('guided_step')[['hold', 'dd']].median().round(1).to_string(), file=f)
    print(f"\nУмова C: записів {M['C'].notna().sum()} вимірюваних, нерухомо {(M['C'] < 0.10).sum()}", file=f)
print((OUT / '03_conditions_and_order.txt').read_text(encoding='utf-8'))
