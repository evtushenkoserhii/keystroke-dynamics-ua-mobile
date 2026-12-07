"""Варіант протоколу «без однієї умови» (leave-one-condition-out).

Для кожної впорядкованої пари записів (a, b) і кожної умови z: шаблон – сесії
запису a у двох інших умовах, перевірка – сесія запису b в умові z. Умова
перевірки ніколи не входить у шаблон – і для пар на тому самому апараті, і для
крос-пристроєвих. Кількість пар утричі більша, зерна немає.

Друга частина: EER за умовою перевірки, для умови C також за виміряною
нерухомістю (motion_active_fraction перевірочної сесії).
"""
import itertools, sys
import numpy as np, pandas as pd
from common import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); rec = pr['records']
vec = B.session_vectors(DS); scale = B.scales(vec, 1e-3)
t = transcription(s)
sess = {}
for sid, r in t.iterrows():
    if r.participant_id in rec:
        sess.setdefault((r.participant_id, r.cond), sid)   # перша сесія умови в записаному порядку
R_ = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
tmpl = {}
for a in R_:
    for z in 'ABC':
        parts = [vec[sess[(a, c)]] for c in 'ABC' if c != z]; dims = set().union(*parts)
        tmpl[(a, z)] = {d: float(np.mean([q[d] for q in parts if d in q])) for d in dims}
rows = []
for a, b in itertools.product(R_, R_):
    if a == b: kind = 'genuine_same_device'
    elif rec[a]['person_id'] == rec[b]['person_id']: kind = 'genuine_cross_device'
    elif rec[a]['device_id'] == rec[b]['device_id']: kind = 'impostor_same_device'
    else: kind = 'impostor_cross_device'
    for z in 'ABC':
        rows.append((kind, a, b, z, B.distance(tmpl[(a, z)], vec[sess[(b, z)]], scale),
                     s.loc[sess[(b, z)], 'motion_active_fraction']))
df = annotate(pd.DataFrame(rows, columns=['kind', 'tmpl_rec', 'probe_rec', 'z', 'score', 'probe_maf']), pr)
assert df.score.notna().all()
df.to_csv(OUT / 'pairs_loco.csv', index=False)

K = df.kind.values; Rf = df.ref_device.values; OWN = (df.own_t & df.own_p).values
GS, GC = K == 'genuine_same_device', K == 'genuine_cross_device'
IS, IC = K == 'impostor_same_device', K == 'impostor_cross_device'; IA = IS | IC
z = df.z.values; m = df.probe_maf.values
comps = {
    'свої, той самий апарат vs усі самозванці': (GS, IA),
    'свої, той самий апарат vs самозванці на тому самому апараті': (GS, IS),
    '  ...лише еталонні апарати дослідника': (GS, IS & Rf),
    '  ...лише апарати студентів': (GS, IS & ~Rf),
    'свої, той самий апарат vs самозванці на іншому апараті': (GS, IC),
    'свої, інший апарат vs усі самозванці': (GC, IA),
    'консервативний набір (own, еталонні = позичені)': (GS & OWN, IA & OWN),
}
L = list(comps)
derived = {
    'різниця: самозванці той самий апарат - інший': lambda r: r[L[1]] - r[L[4]],
    'різниця: самозванці на апаратах студентів - інший': lambda r: r[L[3]] - r[L[4]],
    'різниця: свої інший апарат - той самий': lambda r: r[L[5]] - r[L[0]],
}
res1, n = person_bootstrap(df, comps, B_REPS, derived=derived)

cond = {
    'перевірка в умові A (сидячи)': (GS & (z == 'A'), IA & (z == 'A')),
    'перевірка в умові B (стоячи)': (GS & (z == 'B'), IA & (z == 'B')),
    'перевірка в умові C (на поверхні, як вказано)': (GS & (z == 'C'), IA & (z == 'C')),
    '  C, виміряно нерухомо (< 0,10)': (GS & (z == 'C') & (m < 0.10), IA & (z == 'C') & (m < 0.10)),
    '  C, виміряно рухомо (>= 0,20)': (GS & (z == 'C') & (m >= 0.20), IA & (z == 'C') & (m >= 0.20)),
    '  C, не вимірювано': (GS & (z == 'C') & np.isnan(m), IA & (z == 'C') & np.isnan(m)),
}
C = list(cond)
dcond = {
    'різниця: C - A': lambda r: r[C[2]] - r[C[0]],
    'різниця: C нерухомо - A': lambda r: r[C[3]] - r[C[0]],
    'різниця: B - A': lambda r: r[C[1]] - r[C[0]],
}
res2, _ = person_bootstrap(df, cond, B_REPS, seed=SEED + 1, derived=dcond)
fmt = lambda v: f'{v:.1f}'
with open(OUT / '02_loco_protocol.txt', 'w', encoding='utf-8', newline='\n') as f:
    print(f'Протокол «без однієї умови»: записів {len(R_)}, людей {n}, B = {B_REPS}\n', file=f)
    print(df.groupby('kind').size().to_string(), '\n', file=f)
    print(res1.to_string(index=False, float_format=fmt), file=f)
    print('\nЗа умовою перевірочної сесії (своїх пар на умову = записів):\n', file=f)
    print(res2.to_string(index=False, float_format=fmt), file=f)
print((OUT / '02_loco_protocol.txt').read_text(encoding='utf-8'))
