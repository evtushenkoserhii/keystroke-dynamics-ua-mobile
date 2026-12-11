"""Українська версія рисунків (для україномовного тексту). Описувач KDUA-Mobile: рис. 1 (структура «люди × апарати») і рис. 2 (умова за протоколом
проти виміряного положення й руху). Дані – виводи 01_technical_validation.py.
Назви рисунків – лише в підписах статті, не всередині зображень.
"""
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parents[1]
RES, FIG = HERE / 'results', HERE / 'figures'; FIG.mkdir(exist_ok=True)
REF = {'d_f3bbcafe5e0a': 'R1', 'd_f41461b5266d': 'R2'}
INK, INK2, GRID = '#1f1f1f', '#6b6b6b', '#d9d9d9'
COND = {'A': ('#257de0', 'A\nсидячи'), 'B': ('#f47230', 'B\nстоячи'), 'C': ('#00b894', 'C\nна поверхні')}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': INK2, 'axes.labelcolor': INK,
                     'xtick.color': INK2, 'ytick.color': INK2, 'axes.spines.top': False,
                     'axes.spines.right': False, 'figure.dpi': 300})

def save(fig, name):
    fig.savefig(FIG / f'{name}.png', dpi=300, bbox_inches='tight')
    fig.savefig(FIG / f'{name}.pdf', bbox_inches='tight')
    plt.close(fig)

# ---- Рис. 1: матриця інцидентності для частини корпусу, де особу й апарат розведено ----
inc = pd.read_csv(RES / '01_incidence.csv')
per_dev = inc.groupby('device_id').person_id.nunique()
per_per = inc.groupby('person_id').device_id.nunique()
devs = set(per_dev[per_dev >= 2].index) | set(inc[inc.person_id.isin(per_per[per_per >= 2].index)].device_id)
sub = inc[inc.device_id.isin(devs)]
persons = set(sub.person_id)
sub = inc[inc.person_id.isin(persons) & inc.device_id.isin(devs)]
dorder = sorted(devs, key=lambda x: (-per_dev[x], x not in REF, x))
first = sub.assign(k=sub.device_id.map({d: i for i, d in enumerate(dorder)})).groupby('person_id').k.min()
porder = sorted(persons, key=lambda q: (first[q], -per_per[q], q))
dx = {d: i for i, d in enumerate(dorder)}; py = {q: i for i, q in enumerate(porder)}
fig, ax = plt.subplots(figsize=(6.6, 6.2))
for q in porder:
    ds = sub[sub.person_id == q].device_id.tolist()
    if len(ds) == 2:
        xs = sorted(dx[d] for d in ds)
        ax.plot(xs, [py[q]] * 2, color=INK2, lw=1, zorder=1)
for own, col, lab in (('own', '#257de0', 'власний телефон'), ('borrowed', '#f47230', 'позичений телефон')):
    z = sub[sub.own_device == own]
    ax.scatter(z.device_id.map(dx), z.person_id.map(py), s=34, color=col, edgecolor='white',
               linewidth=1.2, zorder=2, label=lab)
ax.set_xticks(range(len(dorder)))
ax.set_xticklabels([REF.get(d, f'D{i + 1}') for i, d in enumerate(dorder)], rotation=90, fontsize=7)
ax.set_yticks([]); ax.set_ylim(len(porder) - 0.5, -0.5); ax.set_xlim(-0.7, len(dorder) - 0.3)
ax.set_xlabel('Пристрій (R1, R2 – еталонні телефони дослідника)')
ax.set_ylabel(f'Особа ({len(porder)} осіб)')
ax.grid(axis='x', color=GRID, lw=0.6); ax.set_axisbelow(True)
ax.legend(frameon=False, loc='lower right', bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=8)
save(fig, 'fig1_person_device_uk')
print('fig1:', len(porder), 'persons,', len(dorder), 'devices')

# ---- Рис. 2: нахил і частка рухомих відліків гіроскопа за умовою протоколу ----
t = pd.read_csv(RES / '01_conditions.csv')
rng = np.random.default_rng(20261211)
fig, axs = plt.subplots(1, 2, figsize=(6.6, 3.0), gridspec_kw=dict(wspace=0.35))
panels = (('tilt_deg', 'Нахил телефона від горизонталі, °', 10, (0, 90)),
          ('motion_active_fraction', 'Частка відліків гіроскопа в русі', 0.10, (0, 1.02)))
for ax, (col, ylab, thr, ylim) in zip(axs, panels):
    ns = []
    for i, c in enumerate('ABC'):
        v = t.loc[t.cond == c, col].dropna().to_numpy()
        x = i + rng.uniform(-0.22, 0.22, len(v))
        ax.scatter(x, v, s=9, color=COND[c][0], alpha=0.75, edgecolor='none')
        ax.plot([i - 0.3, i + 0.3], [np.median(v)] * 2, color=INK, lw=2, solid_capstyle='round')
        ns.append(len(v))
    ax.axhline(thr, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.set_xticks(range(3)); ax.set_xticklabels([f'{COND[c][1]}\nn = {n}' for c, n in zip('ABC', ns)], fontsize=7.5)
    ax.set_ylim(*ylim); ax.set_xlim(-0.6, 2.6); ax.set_ylabel(ylab)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f'{v:g}'.replace('.', ',')))
    ax.grid(axis='y', color=GRID, lw=0.6); ax.set_axisbelow(True)
for ax, lab in zip(axs, ('а)', 'б)')):
    ax.text(0.5, -0.36, lab, transform=ax.transAxes, ha='center', va='top', fontsize=9, color=INK)
save(fig, 'fig2_condition_compliance_uk')
