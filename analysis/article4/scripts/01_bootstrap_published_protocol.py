"""Таблиця 2×2 на опублікованому протоколі з довірчими інтервалами (бутстреп за людьми).

Додатково: чи бачив шаблон умову перевірочної сесії. Протокол гарантує небачену
умову лише в межах запису; у крос-пристроєвих парах шаблон і перевірка належать
різним записам із різним порядком умов.
"""
import sys
import numpy as np, pandas as pd
from common import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load()
rows = [(k, a, b) for k, pairs in pr['pairs'].items() for a, b in pairs]
df = pd.DataFrame(rows, columns=['kind', 'tmpl_rec', 'probe_rec'])
vec = B.session_vectors(DS); scale = B.scales(vec, 1e-3)
tmpl = {}
for r, sids in pr['enrolment_sessions'].items():
    parts = [vec.get(x, {}) for x in sids]; dims = set().union(*parts)
    tmpl[r] = {d: float(np.mean([q[d] for q in parts if d in q])) for d in dims}
df['score'] = [B.distance(tmpl[a], vec.get(pr['probe_sessions'][b], {}), scale) for a, b in zip(df.tmpl_rec, df.probe_rec)]
df = annotate(df, pr)
tc = {r: {s.loc[x, 'cond'] for x in sids} for r, sids in pr['enrolment_sessions'].items()}
pc = {r: s.loc[x, 'cond'] for r, x in pr['probe_sessions'].items()}
df['cond_seen'] = [pc[b] in tc[a] for a, b in zip(df.tmpl_rec, df.probe_rec)]
df.to_csv(OUT / 'pairs_published_protocol.csv', index=False)

K = df.kind.values; R = df.ref_device.values; OWN = (df.own_t & df.own_p).values
GS, GC = K == 'genuine_same_device', K == 'genuine_cross_device'
IS, IC = K == 'impostor_same_device', K == 'impostor_cross_device'; IA = IS | IC
comps = {
    'свої, той самий апарат vs усі самозванці': (GS, IA),
    'свої, той самий апарат vs самозванці на тому самому апараті': (GS, IS),
    '  ...лише еталонні апарати дослідника': (GS, IS & R),
    '  ...лише апарати студентів': (GS, IS & ~R),
    'свої, той самий апарат vs самозванці на іншому апараті': (GS, IC),
    'свої, інший апарат vs усі самозванці': (GC, IA),
    'консервативний набір (own, еталонні = позичені)': (GS & OWN, IA & OWN),
}
derived = {
    'різниця: самозванці той самий апарат - інший': lambda r: r[list(comps)[1]] - r[list(comps)[4]],
    'різниця: самозванці на апаратах студентів - інший': lambda r: r[list(comps)[3]] - r[list(comps)[4]],
    'різниця: свої інший апарат - той самий': lambda r: r[list(comps)[5]] - r[list(comps)[0]],
}
res, n = person_bootstrap(df, comps, B_REPS, derived=derived)
with open(OUT / '01_bootstrap_published_protocol.txt', 'w', encoding='utf-8', newline='\n') as f:
    print(f'Опублікований протокол, бутстреп за людьми: {n} людей, B = {B_REPS}, зерно {SEED}\n', file=f)
    print(res.to_string(index=False, float_format=lambda v: f'{v:.1f}'), file=f)
    print('\nУмова перевірки вже є в шаблоні (кількість пар):', file=f)
    print(df.groupby(['kind', 'cond_seen']).size().unstack(fill_value=0).to_string(), file=f)
    print('\nЛюди в парах самозванців на тому самому апараті:', file=f)
    for flag, name in ((True, 'еталонні'), (False, 'студентські')):
        q = df[IS & (R == flag)]
        print(f'  {name}: пар {len(q)} (неупорядкованих {len(q)//2}), записів {len(set(q.tmpl_rec))}, '
              f'людей {len(set(q.p_t))}, апаратів {q.d_t.nunique()}', file=f)
print((OUT / '01_bootstrap_published_protocol.txt').read_text(encoding='utf-8'))
