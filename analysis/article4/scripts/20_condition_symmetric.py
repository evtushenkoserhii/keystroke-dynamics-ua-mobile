"""Доопрацювання за рецензією, п. 3: симетрична оцінка впливу умови набору.

У протоколі «без однієї умови» шаблон перевірки в умові A містить сесію C, а шаблон
перевірки в C – лише сесії A і B, тож ефект «C − A» несиметричний. Тут шаблон – ОДНА
сесія в умові x, перевірка – одна сесія в умові y (x ≠ y), для всіх шести впорядкованих
пар умов. Свої – той самий запис; самозванці – інші записи (будь-який апарат) з тими
самими x → y. Ефект умови C оцінено симетрично:
    EER(A↔C) − EER(A↔B),   де A↔C = пари A→C і C→A разом.
Напрямок значення не має: ознаки пари – модулі різниць двох сесій, M0 – симетрична
відстань, тож для однієї сесії в шаблоні x→y і y→x дають ту саму множину пар.

Визначення умови: ОСНОВНЕ – за протоколом (усі 81 запис, 243 сесії).
Перевірка чутливості – лише сесії, в яких виміряне положення узгоджене з протоколом:
C пласко (нахил < 10°), A і B не пласко (нахил ≥ 10°); сесії без вимірювання нахилу
виключено.

Моделі: M0 (опублікована базова методика, без навчання); M1 і M1 + С, перенавчені на
парах «одна сесія → одна сесія» (та сама схема згорток, m1lib).
"""
import itertools, sys
import numpy as np, pandas as pd
import lightgbm as lgb
from common import *
from m1lib import PARAMS, NFOLD, record_sessions, person_folds, build_X, model_for

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); rec = pr['records']
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id')
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id').join(S)
COLS_M1 = [c for c in F.columns if c[:2] in ('R_', 'H_', 'G_', 'K_')]
COLS_MC = COLS_M1 + [c for c in F.columns if c.startswith('S_')]
ORD = [(x, y) for x in 'ABC' for y in 'ABC' if x != y]


def cross_pairs(records):
    out = []
    for a, b in itertools.product(records, records):
        if a == b: kind = 'genuine_same_device'
        elif rec[a]['person_id'] == rec[b]['person_id']: kind = 'genuine_cross_device'
        elif rec[a]['device_id'] == rec[b]['device_id']: kind = 'impostor_same_device'
        else: kind = 'impostor_cross_device'
        for x, y in ORD:
            out.append((kind, a, b, x, y, (sess[(a, x)],), sess[(b, y)]))
    return pd.DataFrame(out, columns=['kind', 'tmpl_rec', 'probe_rec', 'x', 'y', 'tmpl_sids', 'probe_sid'])


P = annotate(cross_pairs(recs), pr)
print('пар:', len(P), P.kind.value_counts().to_dict(), flush=True)

# M0
vec = B.session_vectors(DS); scale = B.scales(vec, 1e-3)
P['M0'] = [B.distance(vec[t[0]], vec[p], scale) for t, p in zip(P.tmpl_sids, P.probe_sid)]

# M1, M1 + С на парах «одна сесія → одна сесія»
def train_cross(cols):
    models = {}
    for i, j in itertools.combinations(range(NFOLD), 2):
        tr = [r for r in recs if fold[rec[r]['person_id']] not in (i, j)]
        T = cross_pairs(tr)
        y = T.kind.str.startswith('genuine').values.astype(int)
        X = build_X(F, T, cols)
        w = np.where(y == 1, (y == 0).sum() / max(y.sum(), 1), 1.0)
        m = lgb.LGBMClassifier(**PARAMS); m.fit(X, y, sample_weight=w)
        models[frozenset((i, j))] = m
    return models

def score(cols, models):
    key = np.array([min(k) * 10 + max(k) for k in
                    [model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
                     for a, b in zip(P.tmpl_rec, P.probe_rec)]])
    X = build_X(F, P, cols); out = np.empty(len(P))
    for k in np.unique(key):
        idx = key == k
        out[idx] = 1 - models[frozenset((k // 10, k % 10))].predict_proba(X[idx])[:, 1]
    return out

for nm, cols in (('M1', COLS_M1), ('M1 + С', COLS_MC)):
    P[nm] = score(cols, train_cross(cols)); print(nm, 'готово', flush=True)

# Узгодженість положення з протоколом
flat = s.index.to_series().map(S.S_tilt) < 10
has = s.index.to_series().map(S.S_tilt).notna()
ok_sess = set(s.index[has & (((s.cond == 'C') & flat) | ((s.cond != 'C') & ~flat))])
P['agree'] = [t[0] in ok_sess and p in ok_sess for t, p in zip(P.tmpl_sids, P.probe_sid)]

K = P.kind.values; GS = K == 'genuine_same_device'; IA = P.kind.str.startswith('impostor').values
x, y = P.x.values, P.y.values
def cell(a, b): return (x == a) & (y == b)
def pairset(a, b): return cell(a, b) | cell(b, a)

out = [f'Симетрична оцінка впливу умови: шаблон – одна сесія в умові x, перевірка – одна сесія в умові y; '
       f'свої – той самий запис; B = {B_REPS}\n']
for sub, mask in (('умова за протоколом (основне визначення)', np.ones(len(P), bool)),
                  ('лише сесії з виміряним положенням, узгодженим із протоколом', P.agree.values)):
    ng = {f'{a}↔{b}': int((GS & cell(a, b) & mask).sum()) for a, b in (('A','B'),('A','C'),('B','C'))}
    out.append(f'\n##### {sub}; пар своїх за клітинками: {ng}')
    for model in ('M0', 'M1', 'M1 + С'):
        df = P.assign(score=P[model])
        comps = {'A↔B': (GS & pairset('A', 'B') & mask, IA & pairset('A', 'B') & mask),
                      'A↔C': (GS & pairset('A', 'C') & mask, IA & pairset('A', 'C') & mask),
                 'B↔C': (GS & pairset('B', 'C') & mask, IA & pairset('B', 'C') & mask),
                 'C з будь-якою іншою': (GS & (pairset('A', 'C') | pairset('B', 'C')) & mask,
                                         IA & (pairset('A', 'C') | pairset('B', 'C')) & mask)}
        der = {'ефект C: (A↔C) − (A↔B)': lambda r: r['A↔C'] - r['A↔B'],
               'ефект C: (B↔C) − (A↔B)': lambda r: r['B↔C'] - r['A↔B'],
               'ефект C: (C з іншою) − (A↔B)': lambda r: r['C з будь-якою іншою'] - r['A↔B']}
        res, _ = person_bootstrap(df, comps, B_REPS, seed=SEED + 20, derived=der)
        out += [f'\n=== {model} ===', res[['comparison', 'eer_pct', 'ci_lo', 'ci_hi', 'genuine_pairs', 'impostor_pairs']]
                .to_string(index=False, float_format=lambda v: f'{v:.1f}')]
        print(model, sub[:10], flush=True)

txt = '\n'.join(out) + '\n'
(OUT / '20_condition_symmetric.txt').write_text(txt, encoding='utf-8', newline='\n')
P.drop(columns=['tmpl_sids']).to_csv(OUT / 'pairs_cross_single.csv', index=False)
print(txt)
