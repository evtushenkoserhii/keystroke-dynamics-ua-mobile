"""Парний верифікатор M1 і схема згорток, у якій жодна пара не оцінюється
моделлю, що бачила хоч одну з двох людей.

Згортки. Люди розкладаються на 5 згорток; 11 людей на двох апаратах і люди
з еталонних апаратів розподіляються рівномірно. Для кожної пари згорток {i, j}
навчається модель на трьох інших згортках (10 моделей). Пара людей із згорток
i ≠ j оцінюється моделлю без {i, j}; пара з однієї згортки i – моделлю без
{i, (i+1) mod 5}. Отже, кожну оцінку дає модель, навчена рівно на трьох
згортках, без жодної з двох людей пари: розподіли оцінок своїх і самозванців
порівнянні.

Навчальні пари – структура протоколу «без однієї умови» на людях навчальних
згорток: шаблон із двох умов запису a, перевірка – запис b у третій умові.
Вхід пари – модуль різниці ознак шаблону (середнє двох сесій) і перевірки.
LightGBM із параметрами Статті 3 без підбору.
"""
import itertools, warnings
import numpy as np, pandas as pd
import lightgbm as lgb
from common import *

PARAMS = dict(n_estimators=150, learning_rate=0.15, num_leaves=15, colsample_bytree=0.7,
              subsample=1.0, min_child_samples=20, random_state=SEED, verbose=-1, n_jobs=4)
NFOLD = 5


def record_sessions(pr, s):
    rec = pr['records']; t = transcription(s); sess = {}
    for sid, r in t.iterrows():
        if r.participant_id in rec:
            sess.setdefault((r.participant_id, r.cond), sid)
    return sess


def person_folds(pr):
    rec = pr['records']
    persons = sorted({v['person_id'] for v in rec.values()})
    two = sorted({p for p in persons if sum(v['person_id'] == p for v in rec.values()) > 1})
    ref = sorted({v['person_id'] for v in rec.values() if v['device_id'] in REF} - set(two))
    rest = sorted(set(persons) - set(two) - set(ref))
    rng = np.random.default_rng(SEED); fold = {}
    for grp in (two, ref, rest):
        g = list(rng.permutation(grp))
        start = len(fold) % NFOLD
        for k, p in enumerate(g):
            fold[p] = (start + k) % NFOLD
    return fold


def build_X(F, pairs, cols):
    """Модуль різниці: середнє двох сесій шаблону (без пропусків) проти перевірки."""
    M = F[cols].to_numpy(float); ix = {sid: k for k, sid in enumerate(F.index)}
    cache = {}
    def tmpl(ts):
        if ts not in cache:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', RuntimeWarning)   # ознака відсутня в обох сесіях -> NaN
                cache[ts] = np.nanmean(M[[ix[x] for x in ts]], axis=0)
        return cache[ts]
    T = np.vstack([tmpl(tuple(ts)) for ts in pairs.tmpl_sids])
    Pm = M[[ix[x] for x in pairs.probe_sid]]
    return np.abs(T - Pm)


def loco_pairs(records, rec, sess):
    out = []
    for a, b in itertools.product(records, records):
        if a == b: kind = 'genuine_same_device'
        elif rec[a]['person_id'] == rec[b]['person_id']: kind = 'genuine_cross_device'
        elif rec[a]['device_id'] == rec[b]['device_id']: kind = 'impostor_same_device'
        else: kind = 'impostor_cross_device'
        for z in 'ABC':
            out.append((kind, a, b, z, tuple(sess[(a, c)] for c in 'ABC' if c != z), sess[(b, z)]))
    return pd.DataFrame(out, columns=['kind', 'tmpl_rec', 'probe_rec', 'z', 'tmpl_sids', 'probe_sid'])




def train_models(F, pr, sess, cols, fold):
    rec = pr['records']; models = {}
    for i, j in itertools.combinations(range(NFOLD), 2):
        train_recs = [r for r in sorted(rec) if fold[rec[r]['person_id']] not in (i, j)
                      and all((r, c) in sess for c in 'ABC')]
        P = loco_pairs(train_recs, rec, sess)
        y = P.kind.str.startswith('genuine').values.astype(int)
        X = build_X(F, P, cols)
        w = np.where(y == 1, (y == 0).sum() / max(y.sum(), 1), 1.0)
        m = lgb.LGBMClassifier(**PARAMS); m.fit(X, y, sample_weight=w)
        models[frozenset((i, j))] = m
    return models


def model_for(fi, fj):
    return frozenset((fi, fj)) if fi != fj else frozenset((fi, (fi + 1) % NFOLD))


def score_pairs(F, pairs, cols, models, fold, pr):
    """Повертає 1 − p(свій): низька оцінка – схоже, як у M0."""
    rec = pr['records']
    key = [model_for(fold[rec[a]['person_id']], fold[rec[b]['person_id']])
           for a, b in zip(pairs.tmpl_rec, pairs.probe_rec)]
    X = build_X(F, pairs, cols); out = np.empty(len(pairs))
    key = np.array([min(k) * 10 + max(k) for k in key])
    for k in np.unique(key):
        idx = key == k
        out[idx] = 1 - models[frozenset((k // 10, k % 10))].predict_proba(X[idx])[:, 1]
    return out
