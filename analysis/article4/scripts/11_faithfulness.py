"""Перевірки достовірності пояснень П1, П2, П4 (plan4_v2 §5.6). П3 – у 12_deletion.py.

П1. Реакція на відоме втручання. Для кожного запису: пара «свій, той самий
    апарат» із перевіркою в умові C (апарат пласко, нахил < 10°) мінус така сама
    пара з перевіркою в умові A (апарат у руці). Різниця сумарного внеску кожної
    групи ознак. Пари одного запису пояснює одна й та сама модель, тож сума різниць
    за групами дорівнює повній зміні виходу моделі. Відомо заздалегідь (03_…, 06_…):
    при A → C зсуваються ритм і місце дотику, утримання – ні. Достовірне пояснення
    має приписати падіння групам Р і Г, а не У. Негативний контроль: B − A (зсув
    малий, EER не відрізняється).
    Уточнення після першого прогону: «відома відповідь» має бути задана на рівні
    ВХОДІВ моделі (модуль різниці з шаблоном), а не зсуву медіани. Медіана утримання
    в умові C не зсувається, але розкид і медіани за рядами змінюються, тож вхід
    групи У зростає. Тому П1а порівнює зміну пояснення зі зміною входів кожної групи,
    а П1б перевіряє, чи група, що змінилася найсильніше (С), розрізняє людей у цій
    умові чи лише позначає саму умову.
П2. Перенесення між апаратами. Профіль запису – середній |SHAP| кожної ознаки по
    трьох його парах «свій, той самий апарат», мінус середній профіль усіх записів.
    Рангова кореляція профілів: (а) та сама людина, два апарати – 11 людей;
    (б) різні люди на тому самому апараті; (в) різні люди, різні апарати.
    Пояснення описує людину, якщо (а) > (б). Перестановочний тест.
П4. Сенсорна група: чи пропорційне пояснення реальній користі. Частка |SHAP| групи
    С у M1 + С за підмножинами пар проти фактичного виграшу EER від додавання С
    (M1 − M1 + С на тих самих парах, парний бутстреп за людьми).
"""
import sys
import numpy as np, pandas as pd
from scipy.stats import spearmanr
from common import *
from m1lib import record_sessions, loco_pairs, build_X

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
N_PERM = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
pr, s = load(); rec = pr['records']
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id')
GROUPS = (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'), ('С', 'S_'))
L = []
fmt = lambda v: f'{v:+.3f}'


def load_shap(tag):
    d = pd.read_csv(OUT / f'shap_{tag}_loco.csv.gz')
    feats = [c for c in d.columns if c[:2] in ('R_', 'H_', 'G_', 'K_', 'S_')]
    for g, p in GROUPS:
        cs = [c for c in feats if c.startswith(p)]
        if cs:
            d['g_' + g] = d[cs].sum(axis=1)
    d['person'] = d.tmpl_rec.map(lambda r: rec[r]['person_id'])
    d['flat'] = d.probe_sid.map(S.S_tilt) < 10
    return d, feats


def cluster_boot(values_by_person, B, seed):
    """Середнє по записах із бутстрепом за людьми; values_by_person: person -> масив (записи × k)."""
    keys = list(values_by_person); rng = np.random.default_rng(seed)
    allv = np.vstack([values_by_person[k] for k in keys]); point = allv.mean(axis=0)
    reps = []
    for _ in range(B):
        pick = rng.choice(len(keys), len(keys))
        reps.append(np.vstack([values_by_person[keys[i]] for i in pick]).mean(axis=0))
    lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
    return point, lo, hi, len(allv), len(keys)


for tag, name in (('M1_+_С', 'M1 + С'), ('M1', 'M1')):
    d, feats = load_shap(tag)
    gcols = [c for c in d.columns if c.startswith('g_')]
    gs = d[d.kind == 'genuine_same_device']
    # ---------- П1
    L.append(f'\n===== {name} =====\n\nП1. Зміна сумарного внеску груп у пару «свій», логарифм шансів')
    L.append('    (від\'ємне – група штовхає рішення до «чужий»), середнє по записах, інтервал за людьми\n')
    for lab, zc, cond_c in (('C пласко − A у руці', 'C', True), ('B − A у руці (негативний контроль)', 'B', None)):
        by = {}
        for r, g in gs.groupby('tmpl_rec'):
            a = g[(g.z == 'A') & ~g.flat]; c = g[g.z == zc]
            if cond_c is True:
                c = c[c.flat]
            if len(a) == 1 and len(c) == 1:
                by.setdefault(rec[r]['person_id'], []).append(
                    np.r_[c[gcols].values[0] - a[gcols].values[0], c.score.values[0] - a.score.values[0]])
        by = {k: np.array(v) for k, v in by.items()}
        pt, lo, hi, n, npers = cluster_boot(by, B_REPS, SEED)
        L.append(f'  {lab}: записів {n}, людей {npers}')
        tot = pt[:-1].sum()
        for k, gc in enumerate(gcols):
            L.append(f'    {gc[2:]}: {fmt(pt[k])} [{fmt(lo[k])}; {fmt(hi[k])}]   частка змін {pt[k] / tot:5.2f}')
        L.append(f'    разом (зміна виходу моделі): {fmt(tot)}; зміна оцінки 1 − p(свій): {fmt(pt[-1])} '
                 f'[{fmt(lo[-1])}; {fmt(hi[-1])}]')
    # ---------- П1а: зміна входів за групами (стандартизована на розкид у A)
    if tag == 'M1_+_С':
        Fi = pd.read_csv(OUT / 'session_features.csv', index_col='session_id').join(S)
        sess_ = record_sessions(pr, s)
        rr = [r for r in sorted(rec) if all((r, c) in sess_ for c in 'ABC')]
        Pg = loco_pairs(rr, rec, sess_); Pg = Pg[Pg.kind == 'genuine_same_device'].reset_index(drop=True)
        Xi = pd.DataFrame(build_X(Fi, Pg, feats), columns=feats)
        fl = Pg.probe_sid.map(S.S_tilt).values < 10
        XA = Xi[(Pg.z == 'A').values & ~fl].set_index(Pg.tmpl_rec[(Pg.z == 'A').values & ~fl])
        XC = Xi[(Pg.z == 'C').values & fl].set_index(Pg.tmpl_rec[(Pg.z == 'C').values & fl])
        XB = Xi[(Pg.z == 'B').values].set_index(Pg.tmpl_rec[(Pg.z == 'B').values])
        sd = XA.std()
        L.append('\nП1а. Зміна ВХОДІВ (модуль різниці з шаблоном), у стандартних відхиленнях входу в A,')
        L.append('     середнє по ознаках групи медіан по записах; ті самі записи, що в П1')
        for lab, XX in (('C пласко − A у руці', XC), ('B − A у руці', XB)):
            cm = XA.index.intersection(XX.index); dd = ((XX.loc[cm] - XA.loc[cm]) / sd).median()
            L.append(f'  {lab}: ' + ', '.join(f'{g} {dd[[c for c in feats if c.startswith(p)]].mean():+.2f}'
                                              for g, p in GROUPS))
        # ---------- П1б: група С як позначка умови
        d_ = d.copy(); d_['gen'] = d_.kind.str.startswith('genuine')
        L.append('\nП1б. Середній сумарний внесок групи С: у парах «свій» / у парах «чужий»')
        for lab, m in (('перевірка A, у руці', (d_.z == 'A') & ~d_.flat), ('перевірка B', d_.z == 'B'),
                       ('перевірка C, пласко', (d_.z == 'C') & d_.flat)):
            g1 = d_.loc[m & d_.gen, 'g_С'].mean(); g0 = d_.loc[m & ~d_.gen, 'g_С'].mean()
            L.append(f'  {lab:22s} {g1:+.3f} / {g0:+.3f}   розрізнення (різниця) {g1 - g0:+.3f}')
    # ---------- П2
    prof = gs.groupby('tmpl_rec')[feats].apply(lambda x: x.abs().mean())
    cen = prof - prof.mean()
    recs_ = list(prof.index)
    cats = {'а': [], 'б': [], 'в': []}
    for i in range(len(recs_)):
        for j in range(i + 1, len(recs_)):
            a, b = recs_[i], recs_[j]
            same_p = rec[a]['person_id'] == rec[b]['person_id']; same_d = rec[a]['device_id'] == rec[b]['device_id']
            cat = 'а' if same_p else ('б' if same_d else 'в')
            cats[cat].append((spearmanr(cen.loc[a], cen.loc[b])[0], spearmanr(prof.loc[a], prof.loc[b])[0]))
    L.append('\nП2. Рангова кореляція профілів пояснень двох записів (центровані / сирі)')
    for cat, lab in (('а', 'та сама людина, різні апарати'), ('б', 'різні люди, той самий апарат'),
                     ('в', 'різні люди, різні апарати')):
        v = np.array(cats[cat])
        L.append(f'  ({cat}) {lab:32s} пар {len(v):5d}  медіана ρ {np.median(v[:, 0]):+.3f} / {np.median(v[:, 1]):+.3f}'
                 f'   середнє {v[:, 0].mean():+.3f} / {v[:, 1].mean():+.3f}')
    a_ = np.array(cats['а'])[:, 0]; b_ = np.array(cats['б'])[:, 0]; c_ = np.array(cats['в'])[:, 0]
    rng = np.random.default_rng(SEED)
    for other, lab in ((b_, '(б)'), (c_, '(в)')):
        obs = a_.mean() - other.mean(); pool = np.r_[a_, other]; cnt = 0
        for _ in range(N_PERM):
            p_ = rng.permutation(pool); cnt += (p_[:len(a_)].mean() - p_[len(a_):].mean()) >= obs
        L.append(f'  різниця середніх (а) − {lab}: {obs:+.3f}; перестановочне p = {(cnt + 1) / (N_PERM + 1):.4f}')
    a_two = [ (rec[x]['person_id']) for x in recs_]
    two = {p for p in a_two if a_two.count(p) == 2}
    st = [p for p in two if all(rec[r]['device_id'] not in REF for r in recs_ if rec[r]['person_id'] == p)]
    for p in sorted(st):
        rr = [r for r in recs_ if rec[r]['person_id'] == p]
        L.append(f'  {p} (два студентські апарати): ρ {spearmanr(cen.loc[rr[0]], cen.loc[rr[1]])[0]:+.3f}')

# ---------- П4
L.append('\n===== П4. Сенсорна група: пояснення проти фактичної користі =====\n')
dC, featsC = load_shap('M1_+_С')
m1 = pd.read_csv(OUT / 'pairs_M1_loco.csv'); mC = pd.read_csv(OUT / 'pairs_M1_+_С_loco.csv')
assert (m1.tmpl_rec.values == mC.tmpl_rec.values).all() and (m1.z.values == dC.z.values).all()
df = annotate(mC[['kind', 'tmpl_rec', 'probe_rec', 'z']].copy(), pr)
df['s1'] = m1.score.values; df['sC'] = mC.score.values; df['flat'] = dC.flat.values
absS = dC[[c for c in featsC if c.startswith('S_')]].abs().sum(axis=1).values
absAll = dC[featsC].abs().sum(axis=1).values
K = df.kind.values; z = df.z.values; flat = df.flat.values
GS = K == 'genuine_same_device'; GC = K == 'genuine_cross_device'; IA = df.kind.str.startswith('impostor').values
subsets = {'перевірка A, у руці': (GS & (z == 'A') & ~flat, IA & (z == 'A') & ~flat),
           'перевірка B': (GS & (z == 'B'), IA & (z == 'B')),
           'перевірка C, пласко': (GS & (z == 'C') & flat, IA & (z == 'C') & flat),
           'свої на іншому апараті, усі умови': (GC, IA)}
people = sorted(set(df.p_t) | set(df.p_p)); ix = {p: k for k, p in enumerate(people)}
ti = df.p_t.map(ix).values; pi = df.p_p.map(ix).values; gen = GS | GC
def run(w):
    pw = np.where(gen, w[ti], w[ti] * w[pi]); r = {}
    for k, (g, i) in subsets.items():
        r[k] = 100 * (weighted_eer(df.s1.values[g], pw[g], df.s1.values[i], pw[i])
                      - weighted_eer(df.sC.values[g], pw[g], df.sC.values[i], pw[i]))
    return r
pt = run(np.ones(len(people))); rng = np.random.default_rng(SEED)
R = pd.DataFrame([run(rng.multinomial(len(people), np.full(len(people), 1 / len(people))).astype(float))
                  for _ in range(B_REPS)])
L.append(f'  {"підмножина":36s} частка |SHAP| групи С      виграш EER від С, пункти')
for k, (g, i) in subsets.items():
    m = g | i
    lo, hi = np.percentile(R[k], [2.5, 97.5])
    sh_g = absS[g].sum() / absAll[g].sum(); sh_all = absS[m].sum() / absAll[m].sum()
    L.append(f'  {k:36s} {sh_all:.3f} (у парах «свій» {sh_g:.3f})       {pt[k]:+5.1f} [{lo:+5.1f}; {hi:+5.1f}]')
(OUT / '11_faithfulness.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
