"""Звичність апарата й позиція в послідовності (plan4_v2 §5.4).

1. Змішана модель на рівні сесії (транскрипція, кроки 2–6, записи протоколу):
     y ~ положення + крок × свій_апарат,  випадковий зсув людини й запису в ній
   y – log медіани DD (літера → літера) або log медіани утримання літер.
   положення – спостережене: у руці сидячи / у руці стоячи / на поверхні
   (нахил < 10°, 08_…), а не задеклароване. Свій апарат – own_device = own і
   не еталонний (еталонні апарати завжди позичені). Крок – 2, 4, 6 як категорія.
2. Узгодженість у межах запису: розкид log DD між трьома сесіями запису,
   свої проти позичених апаратів.
3. EER для записів на своїх і на позичених апаратах (M0, M1 + С, протокол
   «без однієї умови»): свої пари запису проти всіх самозванців.
4. Ті самі люди на своєму й на чужому апараті: лише 4 людини, описово.
"""
import sys, warnings
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
from common import *
warnings.filterwarnings('ignore')

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); rec = pr['records']
t = transcription(s)
t = t[t.participant_id.isin(rec)].copy()
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id')
t['ldd'] = F.R_dd_med; t['lhold'] = F.H_letter_med
t['surface'] = S.S_tilt.reindex(t.index) < 10
t['pos'] = np.where(t.surface, 'поверхня', np.where(t.posture == 'standing', 'стоячи', 'сидячи'))
t['own'] = t.participant_id.map(lambda r: int(rec[r]['own_device'] == 'own' and rec[r]['device_id'] not in REF))
t['person'] = t.participant_id.map(lambda r: rec[r]['person_id'])
t['step'] = t.guided_step.astype(int).astype(str)
t = t.reset_index().drop_duplicates(['participant_id', 'cond']).set_index('session_id')   # одна сесія на умову
L = [f'Сесій {len(t)}, записів {t.participant_id.nunique()}, людей {t.person.nunique()}; '
     f'записів на своєму апараті {t.groupby("participant_id").own.first().sum()}\n',
     'Розподіл положення:', t.pos.value_counts().to_string(), '']

L.append('1. Змішана модель (REML); коефіцієнти в log-одиницях, у дужках – множник exp(β), 95 % інтервал')
for y, lab in (('ldd', 'log медіани DD'), ('lhold', 'log медіани утримання')):
    m = smf.mixedlm(f'{y} ~ C(pos, Treatment("сидячи")) + C(step, Treatment("2")) * own', t,
                    groups='person', re_formula='1', vc_formula={'rec': '0 + C(participant_id)'}).fit(reml=True)
    ci = m.conf_int()
    L.append(f'\n  {lab}:')
    for name in m.fe_params.index:
        if name == 'Intercept':
            continue
        b = m.fe_params[name]; lo, hi = ci.loc[name]
        nice = (name.replace('C(pos, Treatment("сидячи"))[T.', 'положення ').replace('C(step, Treatment("2"))[T.', 'крок ')
                .replace(']', '').replace(':own', ' × свій апарат').replace('own', 'свій апарат'))
        L.append(f'    {nice:34s} {b:+.3f} [{lo:+.3f}; {hi:+.3f}]   ×{np.exp(b):.3f} [{np.exp(lo):.3f}; {np.exp(hi):.3f}]')
    L.append(f'    дисперсія: людина {m.cov_re.iloc[0, 0]:.4f}, запис у людині {m.vcomp[0]:.4f}, залишок {m.scale:.4f}')

# 2. Узгодженість у межах запису
sd = t.groupby('participant_id').agg(sd=('ldd', 'std'), own=('own', 'first'), person=('person', 'first'))
rng = np.random.default_rng(SEED)
def diff_boot(d):
    persons = d.person.unique(); bs = []
    for _ in range(B_REPS):
        pick = rng.choice(persons, len(persons)); dd = pd.concat([d[d.person == p] for p in pick])
        bs.append(dd[dd.own == 1].sd.median() - dd[dd.own == 0].sd.median())
    return np.percentile(bs, [2.5, 97.5])
lo, hi = diff_boot(sd)
L.append(f'\n2. Розкид log DD між трьома сесіями запису (медіана): свій апарат {sd[sd.own == 1].sd.median():.3f} '
         f'(n = {(sd.own == 1).sum()}), позичений {sd[sd.own == 0].sd.median():.3f} (n = {(sd.own == 0).sum()}); '
         f'різниця {sd[sd.own == 1].sd.median() - sd[sd.own == 0].sd.median():+.3f} [{lo:+.3f}; {hi:+.3f}]')

# 3. EER свої / позичені
L.append('\n3. EER, свої пари запису проти всіх самозванців (протокол «без однієї умови»)')
for name, path in (('M0', 'pairs_loco.csv'), ('M1 + С', 'pairs_M1_+_С_loco.csv')):
    df = pd.read_csv(OUT / path)
    own_t = df.tmpl_rec.map(lambda r: rec[r]['own_device'] == 'own' and rec[r]['device_id'] not in REF).values
    GS = (df.kind == 'genuine_same_device').values; IA = df.kind.str.startswith('impostor').values
    comps = {'записи на своєму апараті': (GS & own_t, IA), 'записи на позиченому апараті': (GS & ~own_t, IA)}
    K = list(comps)
    res, _ = person_bootstrap(df, comps, B_REPS, derived={'різниця: позичений - свій': lambda r: r[K[1]] - r[K[0]]})
    L.append(f'  {name}:'); L.append(res.to_string(index=False, float_format=lambda v: f'{v:.1f}'))

# 4. Ті самі люди
L.append('\n4. Люди з записами на своєму й на чужому апараті (медіани за трьома сесіями):')
both = t.groupby('person').own.agg(['min', 'max']); both = both[(both['min'] == 0) & (both['max'] == 1)].index
for p in both:
    g = t[t.person == p]
    o = g[g.own == 1]; b = g[g.own == 0]
    dev_b = 'еталонний' if b.device_id.iloc[0] in REF else 'студентський'
    L.append(f'  {p}: DD свій {np.exp(o.ldd.median()):.0f} мс, чужий ({dev_b}) {np.exp(b.ldd.median()):.0f} мс; '
             f'утримання {np.exp(o.lhold.median()):.0f} / {np.exp(b.lhold.median()):.0f} мс; '
             f'розкид log DD {o.ldd.std():.3f} / {b.ldd.std():.3f}')
L.append(f'  Усього таких людей: {len(both)}. Решта 7 людей із двома записами мають обидва на позичених апаратах.')
(OUT / '13_familiarity_order.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
