"""Чутливіші міри апаратного сигналу, ніж різниця EER.

1. AUC між оцінками самозванців на тому самому апараті й на іншому (M0, M1,
   протокол «без однієї умови»). 0,5 – модель не відрізняє «чужий на моєму
   апараті» від «чужий на іншому». AUC > 0,5 означає, що на спільному апараті
   чужий виглядає ближчим, тобто частина схожості – від апарата.
   Бутстреп за людьми.
2. Класифікатор апарата на ознаках сесії, перевірений на людях, яких не було в
   навчанні: 14 апаратів, на яких набирали двоє й більше людей; поділ – «одна
   людина поза навчанням». Класифікатор – багатокласова логістична регресія
   на стандартизованих ознаках (пропуски заповнено медіаною навчальної частини):
   це зонд «чи є апаратний сигнал», а не модель, тож простий і швидкий.
   Збалансована точність проти перестановочного нуля: мітки апаратів
   переставляються між записами (людина × апарат), тож зв'язок «ознаки – апарат»
   руйнується, а групування сесій за людьми лишається. Окремо для кожної групи.
"""
import sys, warnings
warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from common import *
warnings.filterwarnings('ignore', category=UserWarning)

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
N_PERM = int(sys.argv[2]) if len(sys.argv) > 2 else 200
pr, s = load(); rec = pr['records']
lines = []

# 1. AUC самозванців
def wauc(a, wa, b, wb):
    """P(оцінка a < оцінка b) з вагами: a – той самий апарат, b – інший; низька оцінка = схоже."""
    o = np.argsort(b); bs = b[o]; cw = np.cumsum(wb[o]); tot = wb.sum()
    hi = np.searchsorted(bs, a, side='right'); lo = np.searchsorted(bs, a, side='left')
    above = tot - np.where(hi > 0, cw[np.maximum(hi - 1, 0)], 0)
    ties = np.where(hi > 0, cw[np.maximum(hi - 1, 0)], 0) - np.where(lo > 0, cw[np.maximum(lo - 1, 0)], 0)
    if wa.sum() == 0 or tot == 0:
        return np.nan
    return float(np.sum(wa * (above + 0.5 * ties)) / (wa.sum() * tot))

lines.append('1. AUC: самозванець на тому самому апараті ближчий, ніж на іншому?\n')
for name, path in (('M0', 'pairs_loco.csv'), ('M1', 'pairs_M1_loco.csv'), ('M1 без Г', 'pairs_M1_без_Г_loco.csv')):
    df = pd.read_csv(OUT / path)
    people = sorted(set(df.p_t) | set(df.p_p)); ix = {p: k for k, p in enumerate(people)}
    ti = df.p_t.map(ix).values; pi = df.p_p.map(ix).values; sc = df.score.values
    IS = (df.kind == 'impostor_same_device').values; IC = (df.kind == 'impostor_cross_device').values
    R = df.ref_device.values
    def run(w):
        pw = w[ti] * w[pi]
        return {'усі спільні апарати': wauc(sc[IS], pw[IS], sc[IC], pw[IC]),
                'лише еталонні': wauc(sc[IS & R], pw[IS & R], sc[IC], pw[IC]),
                'лише студентські': wauc(sc[IS & ~R], pw[IS & ~R], sc[IC], pw[IC])}
    pt = run(np.ones(len(people))); rng = np.random.default_rng(SEED)
    reps = pd.DataFrame([run(rng.multinomial(len(people), np.full(len(people), 1 / len(people))).astype(float))
                         for _ in range(B_REPS)])
    for k, v in pt.items():
        lo, hi = np.nanpercentile(reps[k], [2.5, 97.5])
        lines.append(f'  {name:9s} {k:22s} AUC {v:.3f} [{lo:.3f}; {hi:.3f}]')

# 2. Класифікатор апарата
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
t = transcription(s).loc[F.index]
t['person'] = t.participant_id.map(lambda r: rec[r]['person_id'] if r in rec else None)
t = t[t.person.notna()]
dev_people = t.groupby('device_id').person.nunique()
shared = dev_people[dev_people >= 2].index
d = t[t.device_id.isin(shared)]
lines.append(f'\n2. Класифікатор апарата: {len(shared)} апаратів, людей {d.person.nunique()}, сесій {len(d)}; '
             f'поділ «одна людина поза навчанням»')
groups = {'усі': list(F.columns)}
groups.update({g: [c for c in F.columns if c.startswith(p)] for g, p in
               (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'))})
def clf():
    return make_pipeline(SimpleImputer(strategy='median'), StandardScaler(),
                         LogisticRegression(C=0.5, max_iter=2000))

def lopo_bacc(X, y, persons):
    pred = np.empty(len(y), dtype=object)
    for p in np.unique(persons):
        tr = persons != p
        if len(np.unique(y[tr])) < 2:
            pred[~tr] = y[tr][0]; continue
        m = clf().fit(X[tr], y[tr]); pred[~tr] = m.predict(X[~tr])
    rec_ = [np.mean(pred[y == c] == c) for c in np.unique(y)]
    return float(np.mean(rec_))

y = d.device_id.values; persons = d.person.values
lines.append(f'  випадковий рівень збалансованої точності: {1 / len(shared):.3f}')
rng = np.random.default_rng(SEED)
for g, cols in groups.items():
    X = F.loc[d.index, cols].to_numpy(float)
    obs = lopo_bacc(X, y, persons)
    # Нуль: апарат кожної людини замінюється апаратом іншої людини (перестановка на рівні людей),
    # тож зв'язок «ознаки людини – апарат» руйнується, а структура «людина – свої сесії» лишається.
    recs_ = d.participant_id.values; ur = np.unique(recs_)
    dev_of = d.groupby('participant_id').device_id.first()
    null = []
    for _ in range(N_PERM):
        perm = dict(zip(ur, rng.permutation(dev_of.loc[ur].values)))
        null.append(lopo_bacc(X, np.array([perm[r] for r in recs_]), persons))
    null = np.array(null)
    lines.append(f'  група {g:4s} збалансована точність {obs:.3f}; нуль: медіана {np.median(null):.3f}, '
                 f'95-й перцентиль {np.percentile(null, 95):.3f}; p = {(1 + np.sum(null >= obs)) / (1 + N_PERM):.3f}')
(OUT / '07_device_signal.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(lines))
