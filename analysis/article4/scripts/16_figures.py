"""Рисунки Статті 4 – у стилі рисунків Статті 3 (чорно-біла гама, як радить видання).

Ідентичність серії передається формою й заповненням маркера (чорне коло – M0,
порожній квадрат – M1 + С), а не кольором; значення підписано прямо. Десятковий
роздільник – кома. Кожен рисунок – PNG (300 dpi) і PDF у Стаття4/Рисунки.

Рис. 1. Структура схрещення: люди × апарати (лише та частина корпусу, що дає
        пари «різні люди, той самий апарат» і «та сама людина, різні апарати»).
Рис. 2. Внесок умови набору проти внеску апарата: різниці EER з інтервалами.
Рис. 3. П2 – перенесення пояснень: рангова кореляція профілів SHAP.
Рис. 4. П3 – видалення ознак за поясненням проти випадкового.

Числа рис. 2 і 4 читаються з results/*.txt (02_…, 06_…, 09_…, 12_…), рис. 1 і 3 –
рахуються з даних і з shap_*.csv.gz; нічого не вводиться вручну.
"""
import re
import numpy as np, pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.stats import spearmanr
from common import *

FIG = OUT.parent / 'Рисунки'
FIG.mkdir(exist_ok=True)
INK, INK2, MUTED, GRID, MID = '#0b0b0b', '#52514e', '#8a8985', '#dedcd6', '#8c8c8c'
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK,
    'axes.titlesize': 10, 'axes.titleweight': 'bold', 'axes.titlecolor': INK, 'axes.titlelocation': 'left',
    'xtick.color': INK2, 'ytick.color': INK2, 'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.6,
    'figure.facecolor': 'white', 'axes.facecolor': 'white', 'savefig.dpi': 300, 'savefig.bbox': 'tight',
    'axes.axisbelow': True,
})
nf = lambda x, d=1: (f'{x:.{d}f}' if round(x, d) != 0 else f'{0:.{d}f}').replace('.', ',').replace('-', '−')
COMMA = matplotlib.ticker.FuncFormatter(lambda v, _: ('%g' % v).replace('.', ',').replace('-', '−'))
M0_STYLE = dict(marker='o', ms=7, mfc=INK, mec=INK, ls='none')
MC_STYLE = dict(marker='s', ms=7, mfc='white', mec=INK, mew=1.6, ls='none')


def save(fig, name):
    fig.savefig(FIG / f'{name}.png'); fig.savefig(FIG / f'{name}.pdf'); plt.close(fig)


def row(path, label, section=None):
    """Рядок «label eer lo hi …» з таблиці results/*.txt; section – заголовок блоку, після якого шукати."""
    txt = (OUT / path).read_text(encoding='utf-8')
    if section:
        txt = txt[txt.index(section):]
    m = re.search(r'^\s*' + re.escape(label) + r'\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)', txt, re.M)
    if not m:
        raise KeyError(f'{label} у {path}')
    return tuple(float(x) for x in m.groups())


pr, s = load(); rec = pr['records']

# ---------------- Рис. 1
P = pd.read_csv(DS / 'data/participants.csv')
P = P[P.participant_id.isin(rec)]
dev_people = P.groupby('device_id').person_id.nunique()
shared = set(dev_people[dev_people >= 2].index)
two = set(P.groupby('person_id').device_id.nunique().loc[lambda x: x >= 2].index)
people = sorted(set(P[P.device_id.isin(shared)].person_id) | two)
devs = sorted(set(P[P.person_id.isin(people)].device_id))
ref = [d for d in sorted(REF) if d in devs]
stud_shared = sorted([d for d in devs if d in shared and d not in REF], key=lambda d: -dev_people[d])
other = [d for d in devs if d not in shared]
cols = ref + stud_shared + other
first = {p: min(cols.index(d) for d in P[P.person_id == p].device_id if d in cols) for p in people}
people = sorted(people, key=lambda p: (-(p in two), first[p], p))
fig, ax = plt.subplots(figsize=(7.2, 6.2))
for i, p in enumerate(people):
    ds_ = list(P[P.person_id == p].device_id)
    xs = [cols.index(d) for d in ds_]
    if len(xs) > 1:
        ax.plot([min(xs), max(xs)], [i, i], color=MID, lw=1.6, zorder=1)
    for d in ds_:
        own = P[(P.person_id == p) & (P.device_id == d)].own_device.iloc[0] == 'own' and d not in REF
        ax.plot(cols.index(d), i, marker='o', ms=6.5, mfc=INK if own else 'white', mec=INK, mew=1.3, zorder=2)
ax.axvspan(-0.5, len(ref) - 0.5, color='#efeeea', zorder=0)
ax.axvline(len(ref) + len(stud_shared) - 0.5, color=MUTED, lw=0.8, ls='--')
ax.axhline(len(two) - 0.5, color=MUTED, lw=0.8, ls='--')
ax.set_xticks(range(len(cols)))
ax.set_xticklabels(['Е1', 'Е2'] + [f'С{k + 1}' for k in range(len(stud_shared))] + [f'О{k + 1}' for k in range(len(other))],
                   fontsize=7.5)
ax.set_yticks([]); ax.set_ylim(len(people) - 0.5, -2.3); ax.set_xlim(-0.6, len(cols) - 0.4)
ax.grid(False)
ax.text(0.5 * (len(ref) - 1), -1.5, 'еталонні\nапарати', ha='center', va='center', fontsize=8, color=INK2)
ax.text(len(ref) + 0.5 * (len(stud_shared) - 1), -1.5, 'апарати студентів',
        ha='center', va='center', fontsize=8, color=INK2)
ax.text(len(ref) + len(stud_shared) + 0.5 * (len(other) - 1), -1.5, 'інші', ha='center', va='center', fontsize=8, color=INK2)
ax.text(1.01, 0.5 * (len(two) - 1), f'{len(two)} людей\nна двох\nапаратах', ha='left', va='center', fontsize=8, color=INK2, transform=ax.get_yaxis_transform())
ax.text(1.01, len(two) + 0.5 * (len(people) - len(two) - 1), f'{len(people) - len(two)} людей\nна одному\nспільному\nапараті',
        ha='left', va='center', fontsize=8, color=INK2, transform=ax.get_yaxis_transform())
ax.set_xlabel('апарат')
ax.legend(handles=[Line2D([], [], marker='o', mfc=INK, mec=INK, ls='none', label='власний апарат учасника'),
                   Line2D([], [], marker='o', mfc='white', mec=INK, ls='none', label='позичений апарат'),
                   Line2D([], [], color=MID, lw=1.6, label='та сама людина на двох апаратах')],
          loc='upper center', bbox_to_anchor=(0.5, -0.08), ncol=3, frameon=False, fontsize=8)
# заголовок усередині рисунка не ставимо: назва – лише в підписі «Рис. N.» під рисунком
save(fig, 'рис1_структура_схрещення')
fig1_stats = dict(people=len(people), devices=len(cols), ref=len(ref), stud=len(stud_shared), other=len(other), two=len(two))

# ---------------- Рис. 2
rows = [
    ('умова: на поверхні − у руці, сидячи', ('09_surface_compliance.txt', 'різниця: C пласко - A у руці', 'EER за положенням апарата в перевірочній сесії, M0'),
     ('09_surface_compliance.txt', 'різниця: C пласко - A у руці', 'EER за положенням апарата в перевірочній сесії, M1 + С')),
    ('умова: стоячи − сидячи', ('02_loco_protocol.txt', 'різниця: B - A', None),
     ('06_m1_verifier.txt', 'різниця: B - A', '=== M1 + С, протокол без однієї умови')),
    ('апарат: чужий на моєму − чужий на іншому', ('02_loco_protocol.txt', 'різниця: самозванці той самий апарат - інший', None),
     ('06_m1_verifier.txt', 'різниця: самозванці той самий апарат - інший', '=== M1 + С, протокол без однієї умови')),
    ('апарат: свій на іншому − свій на тому самому', ('02_loco_protocol.txt', 'різниця: свої інший апарат - той самий', None),
     ('06_m1_verifier.txt', 'різниця: свої інший апарат - той самий', '=== M1 + С, протокол без однієї умови')),
]
fig, ax = plt.subplots(figsize=(7.2, 3.6))
fig2_vals = {}
for i, (lab, a, b) in enumerate(rows):
    for off, src, st, name in ((-0.15, a, M0_STYLE, 'M0'), (0.15, b, MC_STYLE, 'M1 + С')):
        v, lo, hi = row(src[0], src[1], src[2]); fig2_vals[(lab, name)] = (v, lo, hi)
        ax.plot([lo, hi], [i + off, i + off], color=MID, lw=2, zorder=1, solid_capstyle='butt')
        ax.plot(v, i + off, zorder=2, **st)
        ax.text(23.5, i + off, f'{nf(v)} [{nf(lo)}; {nf(hi)}]', va='center', fontsize=8, color=INK2)
ax.axvline(0, color=INK2, lw=1)
ax.set_yticks(range(len(rows))); ax.set_yticklabels([r[0] for r in rows])
ax.set_xlim(-12, 23); ax.xaxis.set_major_formatter(COMMA)
ax.set_xlabel('зміна EER, відсоткові пункти (додатне – гірше)')
ax.text(23.5, -0.55, 'різниця [95 % інтервал]', fontsize=8, color=INK2, va='center')
ax.set_ylim(len(rows) - 0.5, -0.8)
ax.axhline(1.5, color=MUTED, lw=0.8, ls='--')
ax.legend(handles=[Line2D([], [], **M0_STYLE, label='M0, базова методика'),
                   Line2D([], [], **MC_STYLE, label='M1 + С, навчений верифікатор')],
          loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False)
# заголовок усередині рисунка не ставимо: назва – лише в підписі «Рис. N.» під рисунком
save(fig, 'рис2_умова_проти_апарата')

# ---------------- Рис. 3
d = pd.read_csv(OUT / 'shap_M1_+_С_loco.csv.gz')
feats = [c for c in d.columns if c[:2] in ('R_', 'H_', 'G_', 'K_', 'S_')]
gs = d[d.kind == 'genuine_same_device']
prof = gs.groupby('tmpl_rec')[feats].apply(lambda x: x.abs().mean()); cen = prof - prof.mean()
R = list(prof.index); cats = {'а': [], 'б': [], 'в': []}
for i in range(len(R)):
    for j in range(i + 1, len(R)):
        a, b = R[i], R[j]
        cat = 'а' if rec[a]['person_id'] == rec[b]['person_id'] else ('б' if rec[a]['device_id'] == rec[b]['device_id'] else 'в')
        cats[cat].append(spearmanr(cen.loc[a], cen.loc[b])[0])
fig, ax = plt.subplots(figsize=(7.2, 3.0))
labels = {'а': 'та сама людина,\nдва апарати', 'б': 'різні люди,\nтой самий апарат', 'в': 'різні люди,\nрізні апарати'}
rng = np.random.default_rng(SEED)
for i, c in enumerate('абв'):
    v = np.array(cats[c])
    if len(v) > 100:
        q = np.percentile(v, [5, 25, 50, 75, 95])
        ax.plot([q[0], q[4]], [i, i], color=MID, lw=1.2); ax.add_patch(plt.Rectangle((q[1], i - 0.18), q[3] - q[1], 0.36, fc='white', ec=INK, lw=1.1, hatch='///'))
        ax.plot([q[2], q[2]], [i - 0.18, i + 0.18], color=INK, lw=2)
    else:
        ax.plot(v, i + rng.uniform(-0.14, 0.14, len(v)), marker='o', ms=5, mfc='white' if c == 'б' else INK, mec=INK, mew=1, ls='none', alpha=0.9)
    ax.plot(v.mean(), i, marker='D', ms=8, mfc=MID, mec=INK, mew=1.2, ls='none', zorder=3)
    ax.text(1.03, i, f'n = {len(v)}, середнє {nf(v.mean(), 2)}', va='center', fontsize=8, color=INK2,
            transform=ax.get_yaxis_transform())
ax.axvline(0, color=INK2, lw=1)
ax.set_yticks(range(3)); ax.set_yticklabels([labels[c] for c in 'абв']); ax.invert_yaxis()
ax.set_xlim(-1, 1); ax.xaxis.set_major_formatter(COMMA)
ax.set_xlabel('рангова кореляція центрованих профілів пояснень двох записів')
# заголовок усередині рисунка не ставимо: назва – лише в підписі «Рис. N.» під рисунком
ax.legend(handles=[Line2D([], [], marker='D', mfc=MID, mec=INK, ls='none', label='середнє')],
          loc='upper center', bbox_to_anchor=(0.5, -0.28), frameon=False, fontsize=8)
save(fig, 'рис3_перенесення_пояснень')
fig3_means = {c: float(np.mean(v)) for c, v in cats.items()}

# ---------------- Рис. 4
txt = (OUT / '12_deletion.txt').read_text(encoding='utf-8')
full = float(re.search(r'EER ([\d.]+) %', txt).group(1))
ks, top, med, lo, hi = [0], [full], [full], [full], [full]
for m in re.finditer(r'^\s*(\d+)\s+([\d.]+) %\s+([\d.]+) % \[([\d.]+); ([\d.]+)\]', txt, re.M):
    ks.append(int(m.group(1))); top.append(float(m.group(2))); med.append(float(m.group(3)))
    lo.append(float(m.group(4))); hi.append(float(m.group(5)))
fig, ax = plt.subplots(figsize=(7.2, 3.4))
ax.fill_between(ks, lo, hi, fc='white', ec=MID, hatch='\\\\\\', lw=0.8, label='20 випадкових наборів: від мін. до макс.')
ax.plot(ks, med, color=MID, lw=2, marker='o', ms=6, mfc='white', mec=MID, label='випадкові набори: медіана')
ax.plot(ks, top, color=INK, lw=2, marker='s', ms=7, mfc=INK, mec=INK, label='найважливіші за поясненням (SHAP)')
for k, a, b in zip(ks[1:], top[1:], med[1:]):
    ax.text(k, a + 0.5, nf(a), ha='center', va='bottom', fontsize=8, color=INK)
    ax.text(k + 0.12, b - 0.35, nf(b), ha='left', va='top', fontsize=8, color=INK2,
            bbox=dict(fc='white', ec='none', pad=1))
ax.set_xticks(ks); ax.set_xlabel('кількість видалених ознак k (модель перенавчено)')
ax.set_ylabel('EER, %'); ax.yaxis.set_major_formatter(COMMA); ax.set_ylim(15, 31)
ax.legend(loc='upper left', frameon=False, fontsize=8)
# заголовок усередині рисунка не ставимо: назва – лише в підписі «Рис. N.» під рисунком
save(fig, 'рис4_видалення_ознак')

lines = ['Рис. 1: ' + ', '.join(f'{k} {v}' for k, v in fig1_stats.items()),
         'Рис. 2: ' + '; '.join(f'{k[0]} / {k[1]}: {v}' for k, v in fig2_vals.items()),
         'Рис. 3: середні ρ ' + ', '.join(f'({k}) {v:.3f}' for k, v in fig3_means.items()),
         'Рис. 4: k ' + str(ks) + ' за поясненням ' + str(top) + ' медіана випадкових ' + str(med)]
(OUT / '16_figures.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(lines))
