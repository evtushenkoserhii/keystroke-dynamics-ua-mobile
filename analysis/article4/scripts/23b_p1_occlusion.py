"""П1 з оклюзією – окремий прогін тієї самої частини 23_… з тим самим бутстрепом, що й 11_…
(зерно SEED, ті самі записи в тому самому порядку), щоб інтервали SHAP у табл. 5 збігалися з 11_…
"""
import numpy as np, pandas as pd
from common import *
from m1lib import *
pr, s = load(); rec = pr['records']
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id')
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id').join(S)
ALL = list(F.columns)
GROUPS = (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'), ('С', 'S_'))
gidx = {g: [i for i, c in enumerate(ALL) if c.startswith(p)] for g, p in GROUPS}
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = loco_pairs(recs, rec, sess)
flat = (loco.probe_sid.map(S.S_tilt) < 10).values
models = train_models(F, pr, sess, ALL, fold)
key = np.array([min(k) * 10 + max(k) for k in (model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
                                                 for a, b in zip(loco.tmpl_rec, loco.probe_rec))])
X = build_X(F, loco, ALL)
def raw(Xm):
    out = np.empty(len(Xm))
    for k in np.unique(key):
        idx = key == k; out[idx] = models[frozenset((k // 10, k % 10))].booster_.predict(Xm[idx], raw_score=True)
    return out
C = np.empty((len(X), len(ALL) + 1))
for k in np.unique(key):
    idx = key == k; C[idx] = models[frozenset((k // 10, k % 10))].booster_.predict(X[idx], pred_contrib=True)
lg = raw(X)
ref = {}
for kk in models:
    tr = [r for r in recs if fold[rec[r]['person_id']] not in kk]
    ref[kk] = np.nanmedian(build_X(F, loco_pairs(tr, rec, sess), ALL), axis=0)
occl = np.empty((len(X), len(gidx))); shapg = np.empty((len(X), len(gidx)))
for j, (g, ix) in enumerate(gidx.items()):
    Xo = X.copy()
    for k in np.unique(key):
        idx = key == k; Xo[np.ix_(idx, ix)] = ref[frozenset((k // 10, k % 10))][ix]
    occl[:, j] = lg - raw(Xo); shapg[:, j] = C[:, ix].sum(axis=1)
GS = (loco.kind == 'genuine_same_device').values
by = {}
d = loco.assign(i=np.arange(len(loco)))
for r, g in d[GS].groupby('tmpl_rec'):
    a = g[(g.z == 'A') & ~flat[g.i]]; c = g[(g.z == 'C') & flat[g.i]]
    if len(a) == 1 and len(c) == 1:
        ia, ic = a.i.values[0], c.i.values[0]
        by.setdefault(rec[r]['person_id'], []).append(np.r_[shapg[ic] - shapg[ia], occl[ic] - occl[ia]])
keys = list(by); allv = np.vstack([np.array(by[k]) for k in keys]); pt = allv.mean(axis=0)
rng = np.random.default_rng(SEED)
reps = []
for _ in range(2000):
    pick = rng.choice(len(keys), len(keys))
    reps.append(np.vstack([np.array(by[keys[i]]) for i in pick]).mean(axis=0))
lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
L = [f'П1: зміна внеску груп «C пласко − A у руці», пари «свій, той самий апарат»; записів {len(allv)}, людей {len(keys)}',
     'Оклюзія: вихід моделі мінус вихід із входами групи, заміненими медіаною входів навчальних пар тієї самої моделі.',
     f'  {"група":6s} {"SHAP":>26s} {"оклюзія":>26s}']
n = len(gidx)
for j, g in enumerate(gidx):
    L.append(f'  {g:6s} {pt[j]:+8.3f} [{lo[j]:+.3f}; {hi[j]:+.3f}]   {pt[n+j]:+8.3f} [{lo[n+j]:+.3f}; {hi[n+j]:+.3f}]')
(OUT / '23b_p1_occlusion.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
