"""Поведінка виправлення як окрема група ознак (plan4_v2 §5.5).

1. Забруднення ритму: латентність DD усередині серії Backspace, на вході в серію
   і на виході з неї проти звичайної пари «літера → літера», за сесією (транскрипція).
   Пілот: усередині серії інтервали втричі коротші.
2. Моделі на одній групі ознак (той самий парний верифікатор і схема згорток, що й M1):
   лише Р, лише У, лише Г, лише В. EER своїх на тому самому апараті й на іншому
   проти всіх самозванців; різниця «інший − той самий» – чи сильніше втрачає
   модель на виправленнях при зміні апарата, ніж модель на ритмі.
3. Частка Backspace за завданням – у 04_…; ICC ознак групи – у 05_….
"""
import sys
import numpy as np, pandas as pd
from common import *
from m1lib import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); rec = pr['records']; t = transcription(s)
dg = pd.read_csv(DS / 'data/features/digraphs.csv.gz')
dg = dg[dg.session_id.isin(t.index) & ~dg.long_pause]
kinds = {
    'літера → літера': (dg.key_class_1 == 'LETTER') & (dg.key_class_2 == 'LETTER'),
    'усередині серії Backspace': (dg.key_class_1 == 'BACKSPACE') & (dg.key_class_2 == 'BACKSPACE'),
    'вхід у серію (→ Backspace)': (dg.key_class_1 != 'BACKSPACE') & (dg.key_class_2 == 'BACKSPACE'),
    'вихід із серії (Backspace →)': (dg.key_class_1 == 'BACKSPACE') & (dg.key_class_2 != 'BACKSPACE'),
}
med = pd.DataFrame({k: dg[m].groupby('session_id').dd_ms.median() for k, m in kinds.items()})
L = ['1. Медіана DD за сесією, мс (медіана по сесіях; відношення до «літера → літера» – медіана по сесіях, де є обидва)\n']
for k in kinds:
    v = med[k].dropna(); r = (med[k] / med['літера → літера']).dropna()
    L.append(f'  {k:30s} сесій {len(v):3d}  {v.median():6.1f} мс   відношення {r.median():.2f}')
n_in = int(kinds['усередині серії Backspace'].sum()); n_all = int((~dg.key_class_1.isna()).sum())
L.append(f'  пар усередині серій: {n_in} з {n_all} ({100 * n_in / n_all:.1f} %); у групі Р вони не беруть участі '
         f'(Р будується лише на парах «літера → літера»)')

F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = loco_pairs(recs, rec, sess)
L.append('\n2. Моделі на одній групі ознак, протокол «без однієї умови», EER %, інтервал за людьми\n')
rows = []
for g, p in (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_')):
    cols = [c for c in F.columns if c.startswith(p)]
    models = train_models(F, pr, sess, cols, fold)
    df = loco.copy(); df['score'] = score_pairs(F, df, cols, models, fold, pr); df = annotate(df, pr)
    K = df.kind.values; IA = df.kind.str.startswith('impostor').values
    comps = {'той самий апарат': (K == 'genuine_same_device', IA), 'інший апарат': (K == 'genuine_cross_device', IA)}
    res, _ = person_bootstrap(df, comps, B_REPS, derived={'різниця': lambda r: r['інший апарат'] - r['той самий апарат']})
    r = res.set_index('comparison')
    rows.append((g, len(cols), *[f'{r.loc[k, "eer_pct"]:.1f} [{r.loc[k, "ci_lo"]:.1f}; {r.loc[k, "ci_hi"]:.1f}]'
                                 for k in ('той самий апарат', 'інший апарат', 'різниця')]))
L.append(f'  {"група":6s} {"ознак":>5s}   {"свої, той самий апарат":24s} {"свої, інший апарат":24s} різниця')
for row in rows:
    L.append(f'  {row[0]:6s} {row[1]:5d}   {row[2]:24s} {row[3]:24s} {row[4]}')
(OUT / '14_corrections_group.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
