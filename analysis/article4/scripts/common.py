"""Спільне завантаження для обчислень Статті 4.

Набір шукається в ../../dataset відносно цього файлу (тобто Claude/dataset),
або там, куди вказує змінна середовища KDUA_DATASET. Базова методика береться
з опублікованого dataset/code/baseline_eer.py без змін, тож числа збігаються
з baseline.md.
"""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd

_HERE = Path(__file__).resolve()
# у репозиторії набору: analysis/article4/scripts → корінь репозиторію – parents[3]
_DEF = _HERE.parents[3] if (_HERE.parents[3] / 'splits').exists() else _HERE.parents[2] / 'dataset'
DS = Path(os.environ.get('KDUA_DATASET', _DEF))
sys.path.insert(0, str(DS / 'code'))
import baseline_eer as B  # noqa: E402

# Два еталонні апарати дослідника: будь-яка сесія на них – позичений апарат.
REF = {'d_f3bbcafe5e0a', 'd_f41461b5266d'}
OUT = Path(__file__).resolve().parents[1] / 'results'
SEED = 20261027


def cond_of(row):
    """Умова за протоколом: A сидячи, B стоячи, C на поверхні (інструкція, не спостереження)."""
    if row['hold_style'] == 'on_surface':
        return 'C'
    return 'B' if row['posture'] == 'standing' else 'A'


def load():
    pr = json.loads((DS / 'splits/verification_protocol.json').read_text(encoding='utf-8'))
    s = pd.read_csv(DS / 'data/sessions.csv')
    s['cond'] = s.apply(cond_of, axis=1)
    return pr, s.set_index('session_id')


def transcription(s):
    t = s[(s.task_code == 'transcribe_ua') & s.guided_step.between(2, 6)]
    return t.sort_values('guided_step', kind='mergesort')


def annotate(df, pr):
    rec = pr['records']
    for side, col in (('t', 'tmpl_rec'), ('p', 'probe_rec')):
        df['p_' + side] = df[col].map(lambda r: rec[r]['person_id'])
        df['d_' + side] = df[col].map(lambda r: rec[r]['device_id'])
        df['own_' + side] = df[col].map(
            lambda r: rec[r]['own_device'] == 'own' and rec[r]['device_id'] not in REF)
    df['ref_device'] = df.d_t.isin(REF) & (df.d_t == df.d_p)
    return df


def weighted_eer(g, wg, i, wi):
    """EER з ваговими парами (для бутстрепу за людьми); поріг – кожна спостережена оцінка."""
    g, wg, i, wi = (np.asarray(x, float) for x in (g, wg, i, wi))
    if wg.sum() == 0 or wi.sum() == 0:
        return np.nan
    t = np.unique(np.concatenate([g, i]))
    og = np.argsort(g); gs = g[og]; cg = np.cumsum(wg[og])
    oi = np.argsort(i); is_ = i[oi]; ci = np.cumsum(wi[oi])
    kg = np.searchsorted(gs, t, side='right'); kw = np.where(kg > 0, cg[np.maximum(kg - 1, 0)], 0.0)
    ki = np.searchsorted(is_, t, side='right'); iw = np.where(ki > 0, ci[np.maximum(ki - 1, 0)], 0.0)
    frr = 1 - kw / wg.sum(); far = iw / wi.sum()
    j = np.argmin(np.abs(frr - far))
    return (frr[j] + far[j]) / 2


def person_bootstrap(df, comps, B_reps=2000, seed=SEED, derived=None):
    """Кластерний бутстреп за людьми.

    Люди вибираються з поверненням; пара своїх отримує вагу w[person],
    пара самозванців – w[person_t] * w[person_p]. Так залежність пар однієї
    людини враховано, а не проігноровано. comps: назва -> (маска своїх, маска самозванців).
    """
    people = sorted(set(df.p_t) | set(df.p_p)); ix = {p: k for k, p in enumerate(people)}
    ti = df.p_t.map(ix).values; pi = df.p_p.map(ix).values
    gen = df.kind.str.startswith('genuine').values; sc = df.score.values

    def run(w):
        pw = np.where(gen, w[ti], w[ti] * w[pi])
        r = {k: weighted_eer(sc[g], pw[g], sc[i], pw[i]) for k, (g, i) in comps.items()}
        if derived:
            r.update({k: f(r) for k, f in derived.items()})
        return r

    point = run(np.ones(len(people)))
    rng = np.random.default_rng(seed)
    reps = pd.DataFrame([run(rng.multinomial(len(people), np.full(len(people), 1 / len(people))).astype(float))
                         for _ in range(B_reps)])
    rows = []
    for k in point:
        lo, hi = np.nanpercentile(reps[k], [2.5, 97.5])
        row = dict(comparison=k, eer_pct=100 * point[k], ci_lo=100 * lo, ci_hi=100 * hi)
        if k in comps:
            g, i = comps[k]
            row.update(genuine_pairs=int(g.sum()), impostor_pairs=int(i.sum()),
                       genuine_people=df.p_t[g].nunique(),
                       impostor_people=len(set(df.p_t[i]) | set(df.p_p[i])))
        rows.append(row)
    return pd.DataFrame(rows), len(people)
