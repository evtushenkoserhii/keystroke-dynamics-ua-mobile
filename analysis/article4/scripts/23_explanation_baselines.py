"""Доопрацювання за рецензією, п. 4: базові лінії й альтернативні міри важливості
для перевірок пояснень (модель M1 + С, протокол «без однієї умови»).

Міри важливості групи ознак – усі зведено до ЧАСТКИ від суми по групах, тож їх можна
порівнювати в однакових одиницях:
  SHAP   – середній |TreeSHAP| (модельно-специфічна атрибуція, як у статті);
  gain   – сумарний приріст критерію розбиття в деревах (вбудована міра LightGBM);
  perm   – перестановкова важливість (модельно-незалежна): стовпці групи переставлено
           разом між тестовими парами, приріст EER; 10 перестановок;
  ablat  – вилучення групи з перенавчанням усієї схеми згорток, приріст EER
           (пряма міра користі групи).
П3 (видалення ознак): ранжування за SHAP, gain і перестановковою важливістю – усі на
  НАВЧАЛЬНИХ парах – проти 20 випадкових наборів; k = 1, 2, 5, 10; з перенавчанням.
П4 (виправлено): частка групи С за SHAP і за перестановкою (однакові одиниці) у
  підмножинах пар; приріст EER від С з перенавчанням – окремо, як довідка.
П1 (базова лінія іншим методом атрибуції): оклюзія групи – вихід моделі мінус вихід із
  входами групи, заміненими медіаною входів навчальних пар; зміна «C пласко − A у руці».
  Якщо оклюзія дає той самий знак для групи С, що й SHAP, то «С за власника» – властивість
  моделі, а не артефакт методу пояснення.
"""
import itertools, sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import *
from m1lib import *

N_RAND = int(sys.argv[1]) if len(sys.argv) > 1 else 20
B_REPS = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
N_PERM = 10
pr, s = load(); rec = pr['records']
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id')
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id').join(S)
ALL = list(F.columns)
GROUPS = (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'), ('С', 'S_'))
gidx = {g: [i for i, c in enumerate(ALL) if c.startswith(p)] for g, p in GROUPS}
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = annotate(loco_pairs(recs, rec, sess), pr)
K = loco.kind.values
GS = K == 'genuine_same_device'; GC = K == 'genuine_cross_device'
IA = loco.kind.str.startswith('impostor').values; gen = GS | GC
z = loco.z.values; flat = (loco.probe_sid.map(S.S_tilt) < 10).values
eer = lambda sc, g, i: 100 * weighted_eer(sc[g], np.ones(g.sum()), sc[i], np.ones(i.sum()))

models = train_models(F, pr, sess, ALL, fold)
key = np.array([min(k) * 10 + max(k) for k in
                (model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
                 for a, b in zip(loco.tmpl_rec, loco.probe_rec))])
X = build_X(F, loco, ALL)


def predict_logit(Xm):
    out = np.empty(len(Xm))
    for k in np.unique(key):
        idx = key == k
        out[idx] = models[frozenset((k // 10, k % 10))].booster_.predict(Xm[idx], raw_score=True)
    return out


def contrib(Xm):
    C = np.empty((len(Xm), len(ALL) + 1))
    for k in np.unique(key):
        idx = key == k
        C[idx] = models[frozenset((k // 10, k % 10))].booster_.predict(Xm[idx], pred_contrib=True)
    return C[:, :-1]


logit = predict_logit(X); sc = -logit           # нижча оцінка – схожіше
base_eer = eer(sc, GS, IA)
C = contrib(X)
L = [f'M1 + С, {len(ALL)} ознак; EER «свої, той самий апарат проти всіх самозванців» {base_eer:.1f} %\n']

# ---------- міри важливості груп
imp = {}
imp['SHAP'] = {g: np.abs(C[:, ix]).mean(axis=0).sum() for g, ix in gidx.items()}
gain = np.sum([m.booster_.feature_importance('gain') for m in models.values()], axis=0)
imp['gain'] = {g: gain[ix].sum() for g, ix in gidx.items()}
rng = np.random.default_rng(SEED + 23)
perm = {}
for g, ix in gidx.items():
    d = []
    for _ in range(N_PERM):
        Xp = X.copy(); Xp[:, ix] = X[rng.permutation(len(X))][:, ix]
        d.append(eer(-predict_logit(Xp), GS, IA) - base_eer)
    perm[g] = float(np.mean(d))
imp['perm'] = perm
abl = {}
for g, p in GROUPS:
    cols = [c for c in ALL if not c.startswith(p)]
    mm = train_models(F, pr, sess, cols, fold)
    abl[g] = eer(score_pairs(F, loco, cols, mm, fold, pr), GS, IA) - base_eer
imp['ablat'] = abl
T = pd.DataFrame(imp)
Sh = T.clip(lower=0) / T.clip(lower=0).sum()
L.append('Важливість груп: сирі значення (SHAP – лог. шансів; gain – приріст критерію; perm і ablat – приріст EER, в. п.)')
L.append(T.to_string(float_format=lambda v: f'{v:.3f}'))
L.append('\nТе саме як частка від суми по групах (від\'ємні значення прирівняно до 0):')
L.append(Sh.to_string(float_format=lambda v: f'{v:.3f}'))
L.append('\nВідношення частки до частки за вилученням з перенавчанням (ablat):')
L.append((Sh.div(Sh['ablat'], axis=0)).drop(columns='ablat').to_string(float_format=lambda v: f'{v:.2f}'))
L.append('\nРангова кореляція мір (Спірмен, 5 груп):')
for a_, b_ in itertools.combinations(T.columns, 2):
    L.append(f'  {a_} – {b_}: {spearmanr(T[a_], T[b_])[0]:+.2f}')
print('\n'.join(L), flush=True)

# ---------- П4 у однакових одиницях
L.append('\nП4 (виправлено). Частка групи С за SHAP і за перестановкою в підмножинах пар; '
         'приріст EER від С з перенавчанням (M1 − M1 + С) – з 11_faithfulness.txt, довідково')
subsets = {'перевірка A, у руці': (GS & (z == 'A') & ~flat, IA & (z == 'A') & ~flat),
           'перевірка B': (GS & (z == 'B'), IA & (z == 'B')),
           'перевірка C, пласко': (GS & (z == 'C') & flat, IA & (z == 'C') & flat),
           'свої на іншому апараті, усі умови': (GC, IA)}
for k, (g_, i_) in subsets.items():
    m = g_ | i_
    sh = np.abs(C[m][:, gidx['С']]).sum() / np.abs(C[m]).sum()
    b0 = eer(sc, g_, i_); dp = {}
    for g, ix in gidx.items():
        d = []
        r2 = np.random.default_rng(SEED + 231)
        for _ in range(N_PERM):
            Xp = X.copy(); Xp[:, ix] = X[r2.permutation(len(X))][:, ix]
            d.append(eer(-predict_logit(Xp), g_, i_) - b0)
        dp[g] = max(np.mean(d), 0)
    tot = sum(dp.values())
    L.append(f'  {k:36s} SHAP {sh:.3f}   перестановка {dp["С"] / tot if tot > 0 else np.nan:.3f}'
             f'   (приріст EER від перестановки С {dp["С"]:+.1f} в. п.)')
print('\n'.join(L[-5:]), flush=True)

# ---------- П1: оклюзія груп як альтернативна атрибуція
Ptr_ref = {}
for kk, m_ in models.items():
    tr = [r for r in recs if fold[rec[r]['person_id']] not in kk]
    Ptr = loco_pairs(tr, rec, sess)
    Ptr_ref[kk] = np.nanmedian(build_X(F, Ptr, ALL), axis=0)
occl = np.empty((len(X), len(gidx)))
for j, (g, ix) in enumerate(gidx.items()):
    Xo = X.copy()
    for k in np.unique(key):
        idx = key == k; ref = Ptr_ref[frozenset((k // 10, k % 10))]
        Xo[np.ix_(idx, ix)] = ref[ix]
    occl[:, j] = logit - predict_logit(Xo)
shapg = np.column_stack([C[:, ix].sum(axis=1) for ix in gidx.values()])
L.append('\nП1, базова лінія іншим методом: зміна внеску груп «C пласко − A у руці» у парах «свій, '
         'той самий апарат», лог. шансів, середнє по записах [95 % інтервал за людьми]')
by = {}
d = loco.assign(i=np.arange(len(loco)))
for r, g in d[GS].groupby('tmpl_rec'):
    a = g[(g.z == 'A') & ~flat[g.i]]; c = g[(g.z == 'C') & flat[g.i]]
    if len(a) == 1 and len(c) == 1:
        ia, ic = a.i.values[0], c.i.values[0]
        by.setdefault(rec[r]['person_id'], []).append(np.r_[shapg[ic] - shapg[ia], occl[ic] - occl[ia]])
keys = list(by); allv = np.vstack([np.array(by[k]) for k in keys]); pt = allv.mean(axis=0)
rng = np.random.default_rng(SEED + 1)
reps = np.array([np.vstack([np.array(by[keys[i]]) for i in rng.choice(len(keys), len(keys))]).mean(axis=0)
                 for _ in range(B_REPS)])
lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
L.append(f'  записів {len(allv)}, людей {len(keys)}')
L.append(f'  {"група":6s} {"SHAP":>26s} {"оклюзія":>26s}')
for j, g in enumerate(gidx):
    n = len(gidx)
    L.append(f'  {g:6s} {pt[j]:+8.3f} [{lo[j]:+.3f}; {hi[j]:+.3f}]   {pt[n + j]:+8.3f} [{lo[n + j]:+.3f}; {hi[n + j]:+.3f}]')
print('\n'.join(L[-8:]), flush=True)

# ---------- П3 з альтернативними ранжуваннями (усі – на навчальних парах)
def train_rank():
    sh = np.zeros(len(ALL)); pm = np.zeros(len(ALL)); r3 = np.random.default_rng(SEED + 3)
    for kk, m_ in models.items():
        tr = [r for r in recs if fold[rec[r]['person_id']] not in kk]
        Ptr = loco_pairs(tr, rec, sess); Xt = build_X(F, Ptr, ALL)
        g_ = Ptr.kind.str.startswith('genuine').values
        sh += np.abs(m_.booster_.predict(Xt, pred_contrib=True)[:, :-1]).mean(axis=0)
        lt = m_.booster_.predict(Xt, raw_score=True)
        e0 = weighted_eer(-lt[g_], np.ones(g_.sum()), -lt[~g_], np.ones((~g_).sum()))
        for f in range(len(ALL)):
            Xp = Xt.copy(); Xp[:, f] = Xt[r3.permutation(len(Xt)), f]
            lp = m_.booster_.predict(Xp, raw_score=True)
            pm[f] += weighted_eer(-lp[g_], np.ones(g_.sum()), -lp[~g_], np.ones((~g_).sum())) - e0
    return ([ALL[i] for i in np.argsort(-sh)], [ALL[i] for i in np.argsort(-gain)], [ALL[i] for i in np.argsort(-pm)])

rk_shap, rk_gain, rk_perm = train_rank()
def evaluate(cols):
    mm = train_models(F, pr, sess, cols, fold)
    return eer(score_pairs(F, loco, cols, mm, fold, pr), GS, IA)
L.append(f'\nП3 з альтернативними ранжуваннями (на навчальних парах): EER після видалення k ознак, %; '
         f'випадкові – {N_RAND} наборів')
L.append(f'  {"k":>2s} {"SHAP":>6s} {"gain":>6s} {"перест.":>7s}   випадкові: медіана [мін; макс]')
rng = np.random.default_rng(SEED)
for k in (1, 2, 5, 10):
    e = [evaluate([c for c in ALL if c not in rk[:k]]) for rk in (rk_shap, rk_gain, rk_perm)]
    rnd = np.array([evaluate([c for c in ALL if c not in set(rng.choice(ALL, k, replace=False))])
                    for _ in range(N_RAND)])
    L.append(f'  {k:2d} {e[0]:6.1f} {e[1]:6.1f} {e[2]:7.1f}   {np.median(rnd):.1f} [{rnd.min():.1f}; {rnd.max():.1f}]')
    print(L[-1], flush=True)
L.append('  перші 5 за SHAP: ' + ', '.join(rk_shap[:5]))
L.append('  перші 5 за gain: ' + ', '.join(rk_gain[:5]))
L.append('  перші 5 за перестановкою: ' + ', '.join(rk_perm[:5]))
(OUT / '23_explanation_baselines.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
