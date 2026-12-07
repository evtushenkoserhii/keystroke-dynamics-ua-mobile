"""П3. Видалення ознак за поясненням проти випадкового видалення (з перенавчанням).

Модель M1 + С. Ранжування ознак – за середнім |SHAP| на НАВЧАЛЬНИХ парах 10 моделей
(10_shap.py), тож тестові дані у вибір ознак не потрапляють. Для k = 1, 2, 5, 10:
прибрати k найважливіших, перенавчити всю схему згорток, виміряти EER («свої, той
самий апарат» проти всіх самозванців, протокол «без однієї умови»); порівняти з
N_RAND випадковими наборами по k ознак. Достовірне ранжування погіршує EER
швидше, ніж випадкове.

Окремо: видалення кожної групи цілком – EER і різниця «самозванці на тому самому
апараті − на іншому». Пряма перевірка твердження «група Г несе людину, а не апарат».
"""
import sys
import numpy as np, pandas as pd
from common import *
from m1lib import *

N_RAND = int(sys.argv[1]) if len(sys.argv) > 1 else 20
pr, s = load(); rec = pr['records']
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
F = F.join(pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id'))
ALL = list(F.columns)
rank = list(pd.read_csv(OUT / 'shap_M1_+_С_train_importance.csv', index_col=0).index)
assert set(rank) == set(ALL)
sess = record_sessions(pr, s); fold = person_folds(pr)
recs = [r for r in sorted(rec) if all((r, c) in sess for c in 'ABC')]
loco = annotate(loco_pairs(recs, rec, sess), pr)
K = loco.kind.values
GS = K == 'genuine_same_device'; IS = K == 'impostor_same_device'; IC = K == 'impostor_cross_device'


def evaluate(cols):
    models = train_models(F, pr, sess, cols, fold)
    sc = score_pairs(F, loco, cols, models, fold, pr)
    e = lambda g, i: 100 * weighted_eer(sc[g], np.ones(g.sum()), sc[i], np.ones(i.sum()))
    return e(GS, IS | IC), e(GS, IS) - e(GS, IC)


L = []
full, full_d = evaluate(ALL)
L.append(f'Повна модель M1 + С ({len(ALL)} ознак): EER {full:.1f} %\n')
L.append('Ранжування (навчальні пари): ' + ', '.join(rank[:10]) + ' …\n')
L.append(f'{"k":>3s}  {"за поясненням":>14s}  {"випадково: медіана [мін; макс]":>32s}  частка випадкових, гірших за пояснення')
rng = np.random.default_rng(SEED)
for k in (1, 2, 5, 10):
    top, _ = evaluate([c for c in ALL if c not in rank[:k]])
    rnd = np.array([evaluate([c for c in ALL if c not in set(rng.choice(ALL, k, replace=False))])[0]
                    for _ in range(N_RAND)])
    L.append(f'{k:3d}  {top:13.1f} %  {np.median(rnd):10.1f} % [{rnd.min():.1f}; {rnd.max():.1f}]'
             f'                {np.mean(rnd >= top):.2f}')
    print(L[-1], flush=True)
L.append('\nВидалення групи цілком:')
L.append(f'  {"без групи":10s} {"EER, %":>7s} {"зміна":>7s}   різниця «самозванці той самий апарат − інший»')
L.append(f'  {"(повна)":10s} {full:7.1f} {"":>7s}   {full_d:+.1f}')
for g, p in (('Р', 'R_'), ('У', 'H_'), ('Г', 'G_'), ('В', 'K_'), ('С', 'S_')):
    e_, d_ = evaluate([c for c in ALL if not c.startswith(p)])
    L.append(f'  {g:10s} {e_:7.1f} {e_ - full:+7.1f}   {d_:+.1f}')
(OUT / '12_deletion.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
