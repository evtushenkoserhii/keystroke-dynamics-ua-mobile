"""Доопрацювання за рецензією, п. 1: висновок про апарат як тест еквівалентності.

Межа еквівалентності задана ДО розрахунку: ±5 в. п. (рішення 07.12.2026; менше за третину
ефекту умови C). Еквівалентність встановлено, якщо 90-відсотковий інтервал бутстрепу
(процедура двох однобічних тестів, TOST, α = 0,05) цілком лежить у (−5; +5).
Мінімальний виявний ефект (80 % потужності, двобічний α = 0,05) ≈ 2,80 · SE_бутстрепу.

Окремо від EER – хибний допуск (FAR) і хибне відхилення (FRR) за одним порогом:
  поріг τ_EER – точка рівних помилок для «свої на тому самому апараті проти всіх самозванців»;
  поріг τ_FAR5 – FAR усіх самозванців 5 %.
Поріг перераховується в кожному повторі бутстрепу (оцінка порогу теж має похибку).
  ΔFAR = FAR(самозванці на тому самому апараті) − FAR(на іншому)
  ΔFRR = FRR(свої на іншому апараті) − FRR(свої на тому самому)
Оцінка пари: нижча – схожіше (як у M0); пара допускається, якщо оцінка ≤ τ.
Вхід: оцінки пар протоколу «без однієї умови» з 02_… (M0) і 06_… (M1, M1 без Г, M1 + С).
"""
import sys
import numpy as np, pandas as pd
from common import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
MARGIN = 5.0
MODELS = {'M0': 'pairs_loco.csv', 'M1': 'pairs_M1_loco.csv',
          'M1 без Г': 'pairs_M1_без_Г_loco.csv', 'M1 + С': 'pairs_M1_+_С_loco.csv'}
extra = [a for a in sys.argv[2:]]          # додаткові файли пар, напр. pairs_M2_loco.csv
for f in extra:
    MODELS[f.replace('pairs_', '').replace('_loco.csv', '').replace('_', ' ')] = f


def w_eer_thr(g, wg, i, wi):
    """EER і поріг (оцінка ≤ τ – допуск)."""
    t = np.unique(np.concatenate([g, i]))
    og = np.argsort(g); gs = g[og]; cg = np.cumsum(wg[og])
    oi = np.argsort(i); is_ = i[oi]; ci = np.cumsum(wi[oi])
    kg = np.searchsorted(gs, t, side='right'); acc_g = np.where(kg > 0, cg[np.maximum(kg - 1, 0)], 0.0)
    ki = np.searchsorted(is_, t, side='right'); acc_i = np.where(ki > 0, ci[np.maximum(ki - 1, 0)], 0.0)
    frr = 1 - acc_g / wg.sum(); far = acc_i / wi.sum()
    j = np.argmin(np.abs(frr - far))
    return (frr[j] + far[j]) / 2, t[j]


def w_thr_far(i, wi, target):
    o = np.argsort(i); c = np.cumsum(wi[o]) / wi.sum()
    k = np.searchsorted(c, target, side='right')
    return i[o][max(k - 1, 0)]


def rate(sc, w, thr, accept):
    if w.sum() == 0: return np.nan
    a = sc <= thr
    return (w * (a if accept else ~a)).sum() / w.sum()


def analyse(df):
    people = sorted(set(df.p_t) | set(df.p_p)); ix = {p: k for k, p in enumerate(people)}
    ti = df.p_t.map(ix).values; pi = df.p_p.map(ix).values
    K = df.kind.values; sc = df.score.values
    GS, GC = K == 'genuine_same_device', K == 'genuine_cross_device'
    IS, IC = K == 'impostor_same_device', K == 'impostor_cross_device'; IA = IS | IC
    STU = IS & ~df.ref_device.values
    gen = GS | GC

    def run(w):
        pw = np.where(gen, w[ti], w[ti] * w[pi])
        e = lambda g, i: w_eer_thr(sc[g], pw[g], sc[i], pw[i])[0]
        r = {}
        r['EER свої тот. ап. / усі самозв.'] = e(GS, IA)
        r['dEER самозв.: тот. − інш.'] = e(GS, IS) - e(GS, IC)
        r['dEER самозв. на студ. ап.: тот. − інш.'] = e(GS, STU) - e(GS, IC)
        r['dEER свої: інш. − тот. ап.'] = e(GC, IA) - e(GS, IA)
        za = df.z.values == 'A'; zc = df.z.values == 'C'
        r['dEER умова C − A (за протоколом)'] = e(GS & zc, IA & zc) - e(GS & za, IA & za)
        zb = df.z.values == 'B'
        r['dEER умова B − A (за протоколом)'] = e(GS & zb, IA & zb) - e(GS & za, IA & za)
        r['dd: (умова C − A) − (самозв. тот. − інш.)'] = r['dEER умова C − A (за протоколом)'] - r['dEER самозв.: тот. − інш.']
        r['dd: (умова C − A) − (свої інш. − тот.)'] = r['dEER умова C − A (за протоколом)'] - r['dEER свої: інш. − тот. ап.']
        _, t_eer = w_eer_thr(sc[GS], pw[GS], sc[IA], pw[IA])
        t_f5 = w_thr_far(sc[IA], pw[IA], 0.05)
        for nm, t in (('τ_EER', t_eer), ('τ_FAR5', t_f5)):
            fs, fo = rate(sc[IS], pw[IS], t, True), rate(sc[IC], pw[IC], t, True)
            rs, rc = rate(sc[GS], pw[GS], t, False), rate(sc[GC], pw[GC], t, False)
            r[f'{nm}: FAR самозв. тот. ап.'] = fs; r[f'{nm}: FAR самозв. інш. ап.'] = fo
            r[f'{nm}: dFAR тот. − інш.'] = fs - fo
            r[f'{nm}: FRR свої тот. ап.'] = rs; r[f'{nm}: FRR свої інш. ап.'] = rc
            r[f'{nm}: dFRR інш. − тот.'] = rc - rs
        return r

    point = run(np.ones(len(people)))
    rng = np.random.default_rng(SEED)   # ті самі повтори, що й у 06_ (табл. 2): числа узгоджені
    reps = pd.DataFrame([run(rng.multinomial(len(people), np.full(len(people), 1 / len(people))).astype(float))
                         for _ in range(B_REPS)])
    rows = []
    for k, v in point.items():
        x = 100 * reps[k].dropna()
        lo95, hi95 = np.percentile(x, [2.5, 97.5]); lo90, hi90 = np.percentile(x, [5, 95])
        row = dict(показник=k, оцінка=100 * v, ДІ95_ниж=lo95, ДІ95_верх=hi95)
        if k.startswith('d') or ': d' in k:  # різниці: 90 % інтервал, MDE, еквівалентність
            se = x.std(ddof=1)
            row.update(ДІ90_ниж=lo90, ДІ90_верх=hi90, MDE80=2.80 * se,
                       еквівалентно=bool(lo90 > -MARGIN and hi90 < MARGIN))
        rows.append(row)
    return pd.DataFrame(rows)


out = [f'Еквівалентність внеску апарата, межа ±{MARGIN} в. п. (TOST: 90 % інтервал у межах); '
       f'MDE – мінімальний виявний ефект за 80 % потужності; B = {B_REPS}; протокол «без однієї умови».\n'
       'Кількості пар: свої тот. ап. 243, свої інш. ап. 66 (11 людей), самозв. тот. ап. 378 '
       '(14 на студентських апаратах), самозв. інш. ап. 18 996.']
for name, f in MODELS.items():
    df = pd.read_csv(OUT / f)
    res = analyse(df)
    out += [f'\n=== {name} ===', res.to_string(index=False, float_format=lambda v: f'{v:.1f}')]
    print(name, flush=True)
txt = '\n'.join(out) + '\n'
(OUT / '19_device_equivalence.txt').write_text(txt, encoding='utf-8', newline='\n')
print(txt)
