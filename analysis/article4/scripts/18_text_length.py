"""Тези 7 (лише дисертація): як довжина тексту змінює точність і пояснення M1.

Кожну сесію транскрипції обрізано до перших 25, 50, 75 і 100 % натискань (у порядку
seq_down) – і шаблон, і перевірку. Ознаки груп Р, У, Г, В рахуються тим самим кодом,
що й у 05_… (скопійовано без змін), M1 навчається тією самою схемою згорток (m1lib),
протокол «без однієї умови». Для кожної довжини:
  EER «свої, той самий апарат проти всіх самозванців» з інтервалом за людьми;
  частка середнього |SHAP| за групами (TreeSHAP, pred_contrib) на парах протоколу;
  частка пропусків ознак за групами.
Повна довжина (100 %) має відтворити M1 з 06_… (19,4 %).
"""
import io, sys, warnings
import numpy as np, pandas as pd
from common import *
from m1lib import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
FRACS = (0.25, 0.50, 0.75, 1.00)

pr, s = load(); rec = pr['records']
t = transcription(s)
ks0 = pd.read_csv(DS / 'data/features/keystrokes.csv.gz')
dg0 = pd.read_csv(DS / 'data/features/digraphs.csv.gz')
ks0 = ks0[ks0.session_id.isin(t.index)].copy()
dg0 = dg0[dg0.session_id.isin(t.index)].copy()

NCOL = {0: 12, 1: 11, 2: 11, 3: 5}
ks0['x'] = (ks0.key_col + 0.5) / ks0.key_row.map(NCOL)
ks0 = ks0.sort_values(['session_id', 'seq_down'])
ks0['rank'] = ks0.groupby('session_id').cumcount()
ks0['n_sess'] = ks0.groupby('session_id').seq_down.transform('size')
ks0['next_seq'] = ks0.groupby('session_id').seq_down.shift(-1)
pos = ks0.set_index(['session_id', 'seq_down'])[['key_row', 'x', 'rank']]
nxt = ks0.set_index(['session_id', 'seq_down']).next_seq
dg0 = dg0.join(pos.rename(columns={'key_row': 'row1', 'x': 'x1', 'rank': 'rank1'}), on=['session_id', 'seq_down_1'])
dg0['seq_down_2'] = [nxt.get((a, b), np.nan) for a, b in zip(dg0.session_id, dg0.seq_down_1)]
dg0 = dg0.join(pos.rename(columns={'key_row': 'row2', 'x': 'x2', 'rank': 'rank2'}), on=['session_id', 'seq_down_2'])
nsess = ks0.groupby('session_id').n_sess.first()

L = lambda v: np.log(np.clip(v, 1.0, None))
def iqr(v): return np.subtract(*np.nanpercentile(v, [75, 25])) if len(v) else np.nan
def med(v): return np.nanmedian(v) if len(v) else np.nan


def features(ks, dg):
    rows = []
    for sid, g in dg.groupby('session_id'):
        k = ks[ks.session_id == sid]
        f = {'session_id': sid}
        ll = g[(g.key_class_1 == 'LETTER') & (g.key_class_2 == 'LETTER') & ~g.long_pause]
        for c in ('dd', 'ud', 'uu', 'du'):
            v = ll[c + '_ms'].values
            f[f'R_{c}_med'] = med(L(v)) if c != 'ud' else med(np.sign(v) * np.log1p(np.abs(v)))
            f[f'R_{c}_iqr'] = iqr(L(v)) if c != 'ud' else iqr(np.sign(v) * np.log1p(np.abs(v)))
        same_side = (ll.x1 < 0.5) == (ll.x2 < 0.5)
        dist = (ll.x1 - ll.x2).abs() * 11.5 + (ll.row1 - ll.row2).abs()
        f['R_dd_same_side'] = med(L(ll.dd_ms[same_side].values))
        f['R_dd_alt_side'] = med(L(ll.dd_ms[~same_side].values))
        f['R_dd_near'] = med(L(ll.dd_ms[dist <= 1.5].values))
        f['R_dd_mid'] = med(L(ll.dd_ms[(dist > 1.5) & (dist <= 4)].values))
        f['R_dd_far'] = med(L(ll.dd_ms[dist > 4].values))
        f['R_overlap_share'] = float((ll.ud_ms < 0).mean()) if len(ll) else np.nan
        nl = g[~g.long_pause]
        f['R_dd_letter_space'] = med(L(nl.dd_ms[(nl.key_class_1 == 'LETTER') & (nl.key_class_2 == 'SPACE')].values))
        f['R_dd_space_letter'] = med(L(nl.dd_ms[(nl.key_class_1 == 'SPACE') & (nl.key_class_2 == 'LETTER')].values))
        let = k[k.key_class == 'LETTER']
        f['H_letter_med'] = med(L(let.hold_ms.values)); f['H_letter_iqr'] = iqr(L(let.hold_ms.values))
        for r in (0, 1, 2):
            f[f'H_row{r}_med'] = med(L(let.hold_ms[let.key_row == r].values))
        f['H_space_med'] = med(L(k.hold_ms[k.key_class == 'SPACE'].values))
        f['G_offx_med'] = med(let.offset_x.values); f['G_offx_iqr'] = iqr(let.offset_x.values)
        f['G_offy_med'] = med(let.offset_y.values); f['G_offy_iqr'] = iqr(let.offset_y.values)
        for r in (0, 2):
            f[f'G_offy_row{r}_med'] = med(let.offset_y[let.key_row == r].values)
        sp = k[k.key_class == 'SPACE']
        f['G_space_offx_med'] = med(sp.offset_x.values); f['G_space_offy_med'] = med(sp.offset_y.values)
        isb = (k.key_class == 'BACKSPACE').values
        f['K_bs_share'] = float(isb.mean())
        runs = np.diff(np.flatnonzero(np.diff(np.r_[0, isb.astype(int), 0]) != 0))[::2] if isb.any() else np.array([])
        f['K_bs_runs_per_100'] = 100 * len(runs) / len(k)
        f['K_bs_run_len'] = float(np.mean(runs)) if len(runs) else np.nan
        f['K_pause_before_bs'] = med(L(nl.dd_ms[(nl.key_class_1 != 'BACKSPACE') & (nl.key_class_2 == 'BACKSPACE')].values))
        f['K_dd_inside_run'] = med(L(nl.dd_ms[(nl.key_class_1 == 'BACKSPACE') & (nl.key_class_2 == 'BACKSPACE')].values))
        f['K_return_latency'] = med(L(nl.dd_ms[(nl.key_class_1 == 'BACKSPACE') & (nl.key_class_2 != 'BACKSPACE')].values))
        rows.append(f)
    F = pd.DataFrame(rows).set_index('session_id').reindex(t.index)
    F.index.name = 'session_id'
    # той самий шлях, що й у 05_ → 06_: запис у CSV із 6 значущими цифрами й читання назад
    return pd.read_csv(io.StringIO(F.to_csv(float_format='%.6g', lineterminator='\n')), index_col='session_id')


GROUPS = (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'))
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = loco_pairs(recs, rec, sess)

out = [f'M1 (групи Р, У, Г, В), протокол «без однієї умови», обрізання сесій до частки натискань; B = {B_REPS}\n']
summary = []
for fr in FRACS:
    cut = np.ceil(nsess * fr).astype(int)
    ks = ks0[ks0['rank'] < ks0.session_id.map(cut)]
    dg = dg0[(dg0.rank1 < dg0.session_id.map(cut)) & (dg0.rank2 < dg0.session_id.map(cut))]
    nlet = ks[ks.key_class == 'LETTER'].groupby('session_id').size()
    F = features(ks, dg)
    if fr == 1.0:
        ref = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
        diff = np.nanmax(np.abs(F[ref.columns].to_numpy(float) - ref.to_numpy(float)))
        out.append(f'  контроль: 100 % відтворює session_features.csv, макс. розбіжність {diff:.2e}')
    cols = list(F.columns)
    models = train_models(F, pr, sess, cols, fold)
    df = loco.copy(); df['score'] = score_pairs(F, df, cols, models, fold, pr); df = annotate(df, pr)
    K = df.kind.values
    GS = K == 'genuine_same_device'; IA = df.kind.str.startswith('impostor').values
    res, _ = person_bootstrap(df, {'свої, той самий апарат vs усі самозванці': (GS, IA)}, B_REPS)
    r0 = res.iloc[0]
    # SHAP за групами: тією моделлю, що оцінювала пару
    X = build_X(F, df, cols)
    key = np.array([min(k) * 10 + max(k) for k in
                    [model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
                     for a, b in zip(df.tmpl_rec, df.probe_rec)]])
    C = np.empty((len(df), len(cols)))
    for k in np.unique(key):
        idx = key == k
        C[idx] = models[frozenset((k // 10, k % 10))].booster_.predict(X[idx], pred_contrib=True)[:, :-1]
    A = np.abs(C).mean(axis=0)
    share = {g: A[[i for i, c in enumerate(cols) if c.startswith(p)]].sum() / A.sum() for g, p in GROUPS}
    miss = {g: F[[c for c in cols if c.startswith(p)]].isna().mean().mean() for g, p in GROUPS}
    line = (f'\n{int(fr*100):3d} %: літер на сесію медіана {nlet.median():.0f}; '
            f'EER {r0.eer_pct:.1f} [{r0.ci_lo:.1f}; {r0.ci_hi:.1f}]\n'
            f'   частка |SHAP|: ' + ', '.join(f'{g} {v:.2f}' for g, v in share.items()) +
            f'\n   сумарний середній |SHAP| (лог. шансів): {A.sum():.3f}; |вихід моделі| середній: {np.abs(C.sum(axis=1) + 0).mean():.3f}'
            f'\n   частка пропусків: ' + ', '.join(f'{g} {v:.3f}' for g, v in miss.items()))
    out.append(line); print(line, flush=True)
    summary.append(dict(frac=fr, letters=nlet.median(), eer=r0.eer_pct, lo=r0.ci_lo, hi=r0.ci_hi,
                        total_abs_shap=A.sum(), **{f'share_{g}': v for g, v in share.items()}, **{f'miss_{g}': v for g, v in miss.items()}))
    df[['kind', 'tmpl_rec', 'probe_rec', 'z', 'score']].to_csv(OUT / f'pairs_len{int(fr*100)}.csv', index=False)

pd.DataFrame(summary).to_csv(OUT / '18_text_length.csv', index=False, float_format='%.4f')
(OUT / '18_text_length.txt').write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(out))

# Різниці EER між довжинами – спільний бутстреп за людьми (ті самі ваги для всіх довжин)
parts = []
for fr in FRACS:
    d_ = annotate(pd.read_csv(OUT / f'pairs_len{int(fr*100)}.csv'), pr); d_['len'] = int(fr * 100); parts.append(d_)
ALLP = pd.concat(parts, ignore_index=True)
comps = {}
for fr in FRACS:
    n = int(fr * 100); m = (ALLP.len == n).values
    comps[f'{n} %'] = (m & (ALLP.kind == 'genuine_same_device').values, m & ALLP.kind.str.startswith('impostor').values)
der = {'різниця 25 − 100 %': lambda r: r['25 %'] - r['100 %'], 'різниця 50 − 100 %': lambda r: r['50 %'] - r['100 %'],
       'різниця 75 − 100 %': lambda r: r['75 %'] - r['100 %'], 'різниця 25 − 50 %': lambda r: r['25 %'] - r['50 %']}
res, _ = person_bootstrap(ALLP, comps, B_REPS, seed=SEED + 7, derived=der)
txt = '\nСпільний бутстреп за людьми, EER і різниці, пункти:\n' + res[['comparison', 'eer_pct', 'ci_lo', 'ci_hi']].to_string(index=False, float_format=lambda v: f'{v:.1f}')
with open(OUT / '18_text_length.txt', 'a', encoding='utf-8', newline='\n') as fh:
    fh.write(txt + '\n')
print(txt)
