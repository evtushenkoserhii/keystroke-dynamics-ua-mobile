"""Доопрацювання за рецензією, п. 2: сильніша модель M2 і ознаки дотику.

M2 – той самий парний верифікатор (модулі різниць шаблон − перевірка, LightGBM), але
  1) ширший набір ознак: 36 ознак M1 + медіана log DD для 25 найчастіших пар
     «літера → літера» + медіана log утримання для 15 найчастіших літер (текст
     транскрипції однаковий, тож ці пари й літери є в кожній сесії);
  2) параметри підбираються ВСЕРЕДИНІ навчальних згорток: для кожної з 10 моделей три
     навчальні згортки ділимо «2 – навчання, 1 – перевірка» (3 повороти), обираємо
     параметри з найменшим середнім EER, перенавчаємо на трьох згортках. Люди пари, що
     оцінюється, у підборі не беруть участі.
M2 + Т – те саме з ознаками дотику (медіана й розмах touch_major, touch_minor,
  touch_size на літерах). Якщо апарат їх не повідомляє (менше 4 різних значень у сесії),
  ознака – пропуск. Тиск не використано: сталий у 231 з 243 сесій аналізу.
Вихід: results/pairs_M2_loco.csv, pairs_M2_+_Т_loco.csv (оцінки пар протоколу
«без однієї умови») і 22_m2_stronger.txt (EER за порівняннями з інтервалом за людьми).
"""
import itertools, sys, warnings
import numpy as np, pandas as pd
import lightgbm as lgb
from common import *
from m1lib import (NFOLD, record_sessions, person_folds, build_X, loco_pairs, model_for)

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); rec = pr['records']
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
ids = sorted({sess[(r, c)] for r in recs for c in 'ABC'})

F1 = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
dg = pd.read_csv(DS / 'data/features/digraphs.csv.gz'); dg = dg[dg.session_id.isin(ids)]
ks = pd.read_csv(DS / 'data/features/keystrokes.csv.gz'); ks = ks[ks.session_id.isin(ids)]
ll = dg[(dg.key_class_1 == 'LETTER') & (dg.key_class_2 == 'LETTER') & ~dg.long_pause]
top_dg = ll.groupby('digraph').session_id.nunique().sort_values(ascending=False).index[:25]
let = ks[ks.key_class == 'LETTER']
top_k = let.groupby('key_code').session_id.nunique().sort_values(ascending=False).index[:15]
L = lambda v: np.log(np.clip(v, 1.0, None))
D = (ll[ll.digraph.isin(top_dg)].assign(v=lambda d: L(d.dd_ms))
     .pivot_table(index='session_id', columns='digraph', values='v', aggfunc='median'))
D.columns = [f'R_dg_{c}' for c in D.columns]
Hk = (let[let.key_code.isin(top_k)].assign(v=lambda d: L(d.hold_ms))
      .pivot_table(index='session_id', columns='key_code', values='v', aggfunc='median'))
Hk.columns = [f'H_key_{c}' for c in Hk.columns]
def touch(g):
    out = {}
    for c in ('touch_major', 'touch_minor', 'touch_size'):
        v = g[c].values
        ok = len(np.unique(v)) > 3
        out[f'T_{c}_med'] = np.median(v) if ok else np.nan
        out[f'T_{c}_iqr'] = np.subtract(*np.percentile(v, [75, 25])) if ok else np.nan
    return pd.Series(out)
T = let.groupby('session_id').apply(touch)
F = F1.join(D).join(Hk).join(T)
COLS_M2 = list(F1.columns) + list(D.columns) + list(Hk.columns)
COLS_M2T = COLS_M2 + list(T.columns)

GRID = [dict(n_estimators=n, learning_rate=lr, num_leaves=nl, colsample_bytree=0.5,
             subsample=0.8, subsample_freq=1, min_child_samples=20)
        for n in (300, 600) for lr in (0.03, 0.1) for nl in (7, 31)]
BASE = dict(random_state=SEED, verbose=-1, n_jobs=4)


def fit(P, cols, prm):
    y = P.kind.str.startswith('genuine').values.astype(int)
    w = np.where(y == 1, (y == 0).sum() / max(y.sum(), 1), 1.0)
    m = lgb.LGBMClassifier(**prm, **BASE); m.fit(build_X(F, P, cols), y, sample_weight=w)
    return m


def eer_plain(P, sc):
    g = P.kind.str.startswith('genuine').values
    return weighted_eer(sc[g], np.ones(g.sum()), sc[~g], np.ones((~g).sum()))


def train_tuned(cols, log):
    models = {}
    for i, j in itertools.combinations(range(NFOLD), 2):
        tf = [f for f in range(NFOLD) if f not in (i, j)]
        best, best_e = None, 9
        for prm in GRID:
            es = []
            for v in tf:
                tr = [r for r in recs if fold[rec[r]['person_id']] in tf and fold[rec[r]['person_id']] != v]
                va = [r for r in recs if fold[rec[r]['person_id']] == v]
                m = fit(loco_pairs(tr, rec, sess), cols, prm)
                Pv = loco_pairs(va, rec, sess)
                es.append(eer_plain(Pv, 1 - m.predict_proba(build_X(F, Pv, cols))[:, 1]))
            e = float(np.mean(es))
            if e < best_e: best, best_e = prm, e
        log.append(f'  модель без згорток {{{i},{j}}}: {best} (внутрішній EER {100*best_e:.1f} %)')
        tr = [r for r in recs if fold[rec[r]['person_id']] in tf]
        models[frozenset((i, j))] = fit(loco_pairs(tr, rec, sess), cols, best)
        print(i, j, best_e, flush=True)
    return models


def score(P, cols, models):
    key = np.array([min(k) * 10 + max(k) for k in
                    [model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
                     for a, b in zip(P.tmpl_rec, P.probe_rec)]])
    X = build_X(F, P, cols); out = np.empty(len(P))
    for k in np.unique(key):
        idx = key == k
        out[idx] = 1 - models[frozenset((k // 10, k % 10))].predict_proba(X[idx])[:, 1]
    return out


loco = loco_pairs(recs, rec, sess)
out = [f'M2: {len(COLS_M2)} ознак ({len(F1.columns)} M1 + {D.shape[1]} диграфів DD + {Hk.shape[1]} літер утримання); '
       f'M2 + Т: + {T.shape[1]} ознак дотику. Ознаки дотику повідомляє апарат у '
       f'{int(T.notna().all(axis=1).reindex(ids).sum())} з {len(ids)} сесій. '
       f'Сітка параметрів: {len(GRID)} варіантів, підбір усередині навчальних згорток. B = {B_REPS}\n']
for name, cols in (('M2', COLS_M2), ('M2 + Т', COLS_M2T)):
    log = []
    models = train_tuned(cols, log)
    df = loco.copy(); df['score'] = score(df, cols, models); df = annotate(df, pr)
    df.drop(columns=['tmpl_sids']).to_csv(OUT / f'pairs_{name.replace(" ", "_")}_loco.csv', index=False)
    K = df.kind.values; z = df.z.values
    GS, GC = K == 'genuine_same_device', K == 'genuine_cross_device'
    IS, IC = K == 'impostor_same_device', K == 'impostor_cross_device'; IA = IS | IC
    OWN = (df.own_t & df.own_p).values; Rf = df.ref_device.values
    comps = {'свої, той самий апарат vs усі самозванці': (GS, IA),
             'свої, той самий апарат vs самозванці на тому самому апараті': (GS, IS),
             '  ...лише апарати студентів': (GS, IS & ~Rf),
             'свої, той самий апарат vs самозванці на іншому апараті': (GS, IC),
             'свої, інший апарат vs усі самозванці': (GC, IA),
             'консервативний набір (own)': (GS & OWN, IA & OWN),
             'перевірка в A': (GS & (z == 'A'), IA & (z == 'A')),
             'перевірка в B': (GS & (z == 'B'), IA & (z == 'B')),
             'перевірка в C': (GS & (z == 'C'), IA & (z == 'C'))}
    Lk = list(comps)
    der = {'різниця: самозванці той самий апарат - інший': lambda r: r[Lk[1]] - r[Lk[3]],
           'різниця: свої інший апарат - той самий': lambda r: r[Lk[4]] - r[Lk[0]],
           'різниця: C - A': lambda r: r['перевірка в C'] - r['перевірка в A']}
    res, _ = person_bootstrap(df, comps, B_REPS, derived=der)
    out += [f'\n=== {name} ({len(cols)} ознак) ==='] + log + [res[['comparison', 'eer_pct', 'ci_lo', 'ci_hi']]
            .to_string(index=False, float_format=lambda v: f'{v:.1f}')]
txt = '\n'.join(out) + '\n'
(OUT / '22_m2_stronger.txt').write_text(txt, encoding='utf-8', newline='\n')
print(txt)
