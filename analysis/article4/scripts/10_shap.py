"""Точні SHAP-значення (TreeSHAP) для кожної пари протоколу «без однієї умови».

Кожну пару пояснює та сама модель, що її оцінювала (схема згорток m1lib):
пояснення ніколи не дає модель, яка бачила когось із двох людей пари.
Внески – у логарифмах шансів класу «свій»: додатний внесок штовхає рішення до
«свій», від'ємний – до «чужий»; сума внесків плюс зсув дорівнює виходу моделі.
LightGBM рахує TreeSHAP вбудовано (pred_contrib=True); це той самий точний
алгоритм, що й shap.TreeExplainer у Статті 3, без додаткової залежності.

Вихід для кожної моделі (M1, M1 + С):
  results/shap_<модель>_loco.csv.gz – пара, тип, умова, оцінка, внесок кожної ознаки
  results/shap_<модель>_train_importance.csv – середній |SHAP| кожної ознаки на
      навчальних парах 10 моделей (для П3: ранжування без тестових даних)
"""
import numpy as np, pandas as pd
from common import *
from m1lib import *

pr, s = load(); rec = pr['records']
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
F = F.join(pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id'))
base = [c for c in F.columns if not c.startswith('S_')]
VARIANTS = {'M1': base, 'M1 + С': base + [c for c in F.columns if c.startswith('S_')]}
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = loco_pairs(recs, rec, sess)
rng = np.random.default_rng(SEED)
lines = []
for name, cols in VARIANTS.items():
    models = train_models(F, pr, sess, cols, fold)
    X = build_X(F, loco, cols)
    key = np.array([min(k) * 10 + max(k) for k in
                    (model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
                     for a, b in zip(loco.tmpl_rec, loco.probe_rec))])
    C = np.empty((len(loco), len(cols) + 1))
    for k in np.unique(key):
        idx = key == k
        C[idx] = models[frozenset((k // 10, k % 10))].booster_.predict(X[idx], pred_contrib=True)
    out = loco[['kind', 'tmpl_rec', 'probe_rec', 'z', 'probe_sid']].copy()
    p_gen = 1 / (1 + np.exp(-C.sum(axis=1)))
    out['score'] = 1 - p_gen
    ref = pd.read_csv(OUT / f'pairs_{name.replace(" ", "_")}_loco.csv')
    assert np.allclose(out.score.values, ref.score.values, atol=1e-9), 'SHAP не відтворює оцінки 06_…'
    out = pd.concat([out.reset_index(drop=True),
                     pd.DataFrame(C[:, :-1], columns=cols), pd.Series(C[:, -1], name='bias')], axis=1)
    tag = name.replace(' ', '_')
    out.to_csv(OUT / f'shap_{tag}_loco.csv.gz', index=False, float_format='%.6g', lineterminator='\n')
    # Важливість на навчальних парах (для П3), без тестових даних.
    imp = np.zeros(len(cols))
    for (i, j), m in ((tuple(sorted(k)), m) for k, m in models.items()):
        tr = [r for r in recs if fold[rec[r]['person_id']] not in (i, j)]
        P = loco_pairs(tr, rec, sess)
        Xt = build_X(F, P, cols)
        sub = rng.choice(len(Xt), min(4000, len(Xt)), replace=False)
        imp += np.abs(m.booster_.predict(Xt[sub], pred_contrib=True)[:, :-1]).mean(axis=0) / len(models)
    pd.Series(imp, index=cols, name='mean_abs_shap_train').sort_values(ascending=False).to_csv(
        OUT / f'shap_{tag}_train_importance.csv', lineterminator='\n')
    g = {gname: [c for c in cols if c.startswith(p)] for gname, p in
         (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'), ('С', 'S_')) if any(c.startswith(p) for c in cols)}
    A = np.abs(out[cols]).mean()
    lines.append(f'{name}: {len(out)} пар; SHAP відтворює оцінки 06_… точно')
    lines.append('  частка середнього |SHAP| за групами (усі пари): ' +
                 ', '.join(f'{k} {A[v].sum() / A.sum():.2f}' for k, v in g.items()))
    lines.append('  10 найважливіших ознак (навчальні пари): ' +
                 ', '.join(pd.Series(imp, index=cols).sort_values(ascending=False).index[:10]))
(OUT / '10_shap.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(lines))
