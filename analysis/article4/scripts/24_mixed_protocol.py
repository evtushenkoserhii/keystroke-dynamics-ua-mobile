"""Доопрацювання за рецензією, п. 3: змішана модель з умовою ЗА ПРОТОКОЛОМ (основне
визначення) – поруч із варіантом за спостереженим положенням (13_…, перевірка чутливості).
Формула, дані й випадкові ефекти – ті самі, що в 13_…; змінено лише чинник умови.
"""
import numpy as np, pandas as pd
import statsmodels.formula.api as smf
from common import *

pr, s = load(); rec = pr['records']
t = transcription(s); t = t[t.participant_id.isin(rec)].copy()
F = pd.read_csv(OUT / 'session_features.csv', index_col='session_id')
t['ldd'] = F.R_dd_med; t['lhold'] = F.H_letter_med
t['own'] = t.participant_id.map(lambda r: int(rec[r]['own_device'] == 'own' and rec[r]['device_id'] not in REF))
t['person'] = t.participant_id.map(lambda r: rec[r]['person_id'])
t['step'] = t.guided_step.astype(int).astype(str)
t = t.reset_index().drop_duplicates(['participant_id', 'cond']).set_index('session_id')
L = [f'Сесій {len(t)}, записів {t.participant_id.nunique()}, людей {t.person.nunique()}; умова за протоколом:',
     t.cond.value_counts().sort_index().to_string(), '']
for y, lab in (('ldd', 'log медіани DD'), ('lhold', 'log медіани утримання')):
    m = smf.mixedlm(f'{y} ~ C(cond, Treatment("A")) + C(step, Treatment("2")) * own', t,
                    groups='person', re_formula='1', vc_formula={'rec': '0 + C(participant_id)'}).fit(reml=True)
    ci = m.conf_int(); L.append(f'  {lab}:')
    for name in m.fe_params.index:
        if name == 'Intercept': continue
        b = m.fe_params[name]; lo, hi = ci.loc[name]
        nice = (name.replace('C(cond, Treatment("A"))[T.', 'умова ').replace('C(step, Treatment("2"))[T.', 'крок ')
                .replace(']', '').replace(':own', ' × свій апарат').replace('own', 'свій апарат'))
        L.append(f'    {nice:34s} ×{np.exp(b):.3f} [{np.exp(lo):.3f}; {np.exp(hi):.3f}]')
(OUT / '24_mixed_protocol.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
