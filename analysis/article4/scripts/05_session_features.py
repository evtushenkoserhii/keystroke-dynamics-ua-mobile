"""Ознаки сесії фіксованої довжини, у групах – одиницях пояснення Статті 4.

Р  ритм: латентності на парах «літера → літера» (log мс), за типом пари,
   межі слів, частка перекриття
У  утримання: час утримання літер і пробілу (log мс), за рядом
Г  геометрія дотику: зміщення дотику від центру клавіші в одиницях клавіші.
   Свідомо апаратозалежна група
В  виправлення: частка Backspace, довжина серії, пауза перед виправленням,
   темп усередині серії, затримка повернення до набору

Виключено: pressure (сталий у 470 сесіях із 498), touch_major/minor/size
(нулі в частини виробників). Паузи понад 2 с (long_pause) не входять у
латентності. Пари з Backspace не входять у Р: інакше ритм залежить від
акуратності (plan4_v2 §5.5). Сенсорна група С рахується окремо (07_…).

Вихід: results/session_features.csv – одна сесія на рядок, лише сесії
транскрипції кроків 2–6 (аналізний набір протоколів).
"""
import numpy as np, pandas as pd
from common import *

pr, s = load()
t = transcription(s)
ks = pd.read_csv(DS / 'data/features/keystrokes.csv.gz')
dg = pd.read_csv(DS / 'data/features/digraphs.csv.gz')
ks = ks[ks.session_id.isin(t.index)].copy()
dg = dg[dg.session_id.isin(t.index)].copy()

# Горизонтальна позиція клавіші як частка ширини ряду: ряди 0, 1, 2 мають 12, 11, 11 позицій.
NCOL = {0: 12, 1: 11, 2: 11, 3: 5}
ks['x'] = (ks.key_col + 0.5) / ks.key_row.map(NCOL)
pos = ks.set_index(['session_id', 'seq_down'])[['key_row', 'x']]
ks = ks.sort_values(['session_id', 'seq_down'])
ks['next_seq'] = ks.groupby('session_id').seq_down.shift(-1)
nxt = ks.set_index(['session_id', 'seq_down']).next_seq
dg = dg.join(pos.rename(columns={'key_row': 'row1', 'x': 'x1'}), on=['session_id', 'seq_down_1'])
dg['seq_down_2'] = [nxt.get((a, b), np.nan) for a, b in zip(dg.session_id, dg.seq_down_1)]
dg = dg.join(pos.rename(columns={'key_row': 'row2', 'x': 'x2'}), on=['session_id', 'seq_down_2'])

L = lambda v: np.log(np.clip(v, 1.0, None))
def iqr(v): return np.subtract(*np.nanpercentile(v, [75, 25])) if len(v) else np.nan
def med(v): return np.nanmedian(v) if len(v) else np.nan

rows = []
for sid, g in dg.groupby('session_id'):
    k = ks[ks.session_id == sid]
    f = {'session_id': sid}
    ll = g[(g.key_class_1 == 'LETTER') & (g.key_class_2 == 'LETTER') & ~g.long_pause]
    # Р: ритм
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
    # У: утримання
    let = k[k.key_class == 'LETTER']
    f['H_letter_med'] = med(L(let.hold_ms.values)); f['H_letter_iqr'] = iqr(L(let.hold_ms.values))
    for r in (0, 1, 2):
        f[f'H_row{r}_med'] = med(L(let.hold_ms[let.key_row == r].values))
    f['H_space_med'] = med(L(k.hold_ms[k.key_class == 'SPACE'].values))
    # Г: геометрія дотику
    f['G_offx_med'] = med(let.offset_x.values); f['G_offx_iqr'] = iqr(let.offset_x.values)
    f['G_offy_med'] = med(let.offset_y.values); f['G_offy_iqr'] = iqr(let.offset_y.values)
    for r in (0, 2):
        f[f'G_offy_row{r}_med'] = med(let.offset_y[let.key_row == r].values)
    sp = k[k.key_class == 'SPACE']
    f['G_space_offx_med'] = med(sp.offset_x.values); f['G_space_offy_med'] = med(sp.offset_y.values)
    # В: виправлення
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
F.to_csv(OUT / 'session_features.csv', float_format='%.6g', lineterminator='\n')
groups = {g: [c for c in F.columns if c.startswith(p)] for g, p in
          (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'))}
with open(OUT / '05_session_features.txt', 'w', encoding='utf-8', newline='\n') as fh:
    print(f'Сесій: {len(F)}; ознак: {F.shape[1]}', file=fh)
    for g, cols in groups.items():
        print(f'  група {g}: {len(cols)} ознак; частка пропусків {F[cols].isna().mean().mean():.3f}', file=fh)
    # Індивідуальність кожної ознаки: ICC(1) за записами, транскрипція
    F2 = F.join(t.participant_id)
    print('\nICC(1) за записами (3 сесії на запис, різні умови):', file=fh)
    for c in F.columns:
        g_ = F2.groupby('participant_id')[c]; kk = g_.count().mean()
        msb = g_.mean().var() * kk; msw = g_.var().mean()
        print(f'  {c:22s} {(msb - msw) / (msb + (kk - 1) * msw):6.2f}', file=fh)
print((OUT / '05_session_features.txt').read_text(encoding='utf-8'))
