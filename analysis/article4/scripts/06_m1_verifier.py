"""M1 – навчений парний верифікатор: таблиця 2×2 і умови, на обох протоколах.

Варіанти: M1 (групи Р, У, Г, В), M1 без Г (без апаратозалежної геометрії) і,
якщо поруч є results/sensor_features.csv (08_…, рахується на машині автора),
M1 + С – з сенсорною групою.
Інтервали – той самий бутстреп за людьми, що й для M0 (01_…, 02_…).
"""
import sys
import numpy as np, pandas as pd
from common import *
from m1lib import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); rec = pr['records']
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
sess = record_sessions(pr, s); fold = person_folds(pr)
ALL = list(F.columns)
VARIANTS = {'M1': ALL, 'M1 без Г': [c for c in ALL if not c.startswith('G_')]}
if (OUT / 'sensor_features.csv').exists():
    F = F.join(pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id'))
    VARIANTS['M1 + С'] = ALL + [c for c in F.columns if c.startswith('S_')]

recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = loco_pairs(recs, rec, sess)
pub = pd.DataFrame([(k, a, b) for k, pp in pr['pairs'].items() for a, b in pp],
                   columns=['kind', 'tmpl_rec', 'probe_rec'])
pub['tmpl_sids'] = pub.tmpl_rec.map(lambda r: tuple(pr['enrolment_sessions'][r]))
pub['probe_sid'] = pub.probe_rec.map(pr['probe_sessions'])
pub['z'] = pub.probe_sid.map(s.cond)

def comps_for(df):
    K = df.kind.values; Rf = df.ref_device.values; OWN = (df.own_t & df.own_p).values
    GS, GC = K == 'genuine_same_device', K == 'genuine_cross_device'
    IS, IC = K == 'impostor_same_device', K == 'impostor_cross_device'; IA = IS | IC
    c = {
        'свої, той самий апарат vs усі самозванці': (GS, IA),
        'свої, той самий апарат vs самозванці на тому самому апараті': (GS, IS),
        '  ...лише еталонні апарати дослідника': (GS, IS & Rf),
        '  ...лише апарати студентів': (GS, IS & ~Rf),
        'свої, той самий апарат vs самозванці на іншому апараті': (GS, IC),
        'свої, інший апарат vs усі самозванці': (GC, IA),
        'консервативний набір (own, еталонні = позичені)': (GS & OWN, IA & OWN),
    }
    L = list(c)
    d = {'різниця: самозванці той самий апарат - інший': lambda r: r[L[1]] - r[L[4]],
         'різниця: самозванці на апаратах студентів - інший': lambda r: r[L[3]] - r[L[4]],
         'різниця: свої інший апарат - той самий': lambda r: r[L[5]] - r[L[0]]}
    return c, d

def cond_comps(df):
    K = df.kind.values; z = df.z.values
    m = df.probe_sid.map(s.motion_active_fraction).values
    GS = K == 'genuine_same_device'; IA = df.kind.str.startswith('impostor').values
    c = {'перевірка в умові A (сидячи)': (GS & (z == 'A'), IA & (z == 'A')),
         'перевірка в умові B (стоячи)': (GS & (z == 'B'), IA & (z == 'B')),
         'перевірка в умові C (на поверхні, як вказано)': (GS & (z == 'C'), IA & (z == 'C')),
         '  C, виміряно нерухомо (< 0,10)': (GS & (z == 'C') & (m < 0.10), IA & (z == 'C') & (m < 0.10))}
    L = list(c)
    d = {'різниця: C - A': lambda r: r[L[2]] - r[L[0]], 'різниця: B - A': lambda r: r[L[1]] - r[L[0]]}
    return c, d

fmt = lambda v: f'{v:.1f}'
lines = [f'M1: LightGBM, параметри Статті 3; {NFOLD} згорток за людьми, 10 моделей на трьох згортках; '
         f'B = {B_REPS}\n',
         'Людей за згортками: ' + str(pd.Series(fold).value_counts().sort_index().to_dict()) + '\n']
for name, cols in VARIANTS.items():
    models = train_models(F, pr, sess, cols, fold)
    for pname, P in (('без однієї умови', loco), ('опублікований', pub)):
        df = P.copy(); df['score'] = score_pairs(F, df, cols, models, fold, pr); df = annotate(df, pr)
        df.drop(columns=['tmpl_sids']).to_csv(OUT / f'pairs_{name.replace(" ", "_")}_{"loco" if pname[0]=="б" else "pub"}.csv', index=False)
        c, d = comps_for(df); res, n = person_bootstrap(df, c, B_REPS, derived=d)
        lines += [f'\n=== {name}, протокол {pname} ({len(cols)} ознак) ===', res.to_string(index=False, float_format=fmt)]
        if pname[0] == 'б':
            c2, d2 = cond_comps(df); res2, _ = person_bootstrap(df, c2, B_REPS, seed=SEED + 1, derived=d2)
            lines += ['\nЗа умовою перевірки:', res2.to_string(index=False, float_format=fmt)]
(OUT / '06_m1_verifier.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(lines))
