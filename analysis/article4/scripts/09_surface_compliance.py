"""Умова C («телефон на поверхні»): дві різні міри дотримання і що з них важить.

quality.md і known_issues.md оцінюють умову C за motion_active_fraction
(частка гіроскопних відліків понад 0,02 рад/с): «справді нерухомо» – < 0,10.
Це міра нерухомості. Тут додано міру положення: нахил апарата S_tilt
(кут між віссю z і вертикаллю за медіаною акселерометра, 08_…): < 10° –
апарат лежить пласко. Скрипт показує, що ці міри розходяться, і яка з них
пов'язана з погіршенням EER.

Потребує results/sensor_features.csv (08_…) і results/pairs_*_loco.csv (02_…, 06_…).
"""
import sys
import numpy as np, pandas as pd
from common import *

B_REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
pr, s = load(); t = transcription(s)
S = pd.read_csv(OUT / 'sensor_features.csv', index_col='session_id').join(
    t[['cond', 'motion_active_fraction', 'started_at_utc']])
S['flat'] = np.where(S.S_tilt < 10, 'пласко (< 10°)', 'не пласко')
m = S.motion_active_fraction
S['maf'] = np.select([m < 0.10, m < 0.20, m >= 0.20],
                     ['нерухомо < 0,10', 'гранично', 'рухомо >= 0,20'], default='не вимірювано')
L = []
c = S[S.cond == 'C']
L += ['Сесії умови C (усі сесії транскрипції кроків 2–6):\n',
      pd.crosstab(c.maf, c.flat, margins=True, margins_name='разом').to_string(), '',
      'За датою:', pd.crosstab(c.started_at_utc, c.flat, margins=True, margins_name='разом').to_string(), '',
      'Медіанний рівень кутової швидкості, рад/с (exp медіани log):',
      S.assign(g=np.exp(S.S_gyro_level)).groupby(['cond', 'flat', 'maf']).g.agg(['size', 'median']).round(4).to_string(), '']
a = S[(S.cond != 'C') & (S.S_tilt < 10)]
L += [f'Сесії умов A/B, де апарат лежав пласко: {len(a)} ({", ".join(a.cond + " " + a.started_at_utc)})', '']

sess = {}
for sid, r in t.iterrows():
    sess.setdefault((r.participant_id, r.cond), sid)
for name, path in (('M0', 'pairs_loco.csv'), ('M1', 'pairs_M1_loco.csv'), ('M1 + С', 'pairs_M1_+_С_loco.csv')):
    if not (OUT / path).exists():
        continue
    df = pd.read_csv(OUT / path)
    df['probe_sid'] = [sess[(b, z)] for b, z in zip(df.probe_rec, df.z)]
    flat = (df.probe_sid.map(S.S_tilt) < 10).values; z = df.z.values
    GS = (df.kind == 'genuine_same_device').values; IA = df.kind.str.startswith('impostor').values
    comps = {'A, апарат у руці': (GS & (z == 'A') & ~flat, IA & (z == 'A') & ~flat),
             'C, апарат пласко': (GS & (z == 'C') & flat, IA & (z == 'C') & flat),
             'C, не пласко': (GS & (z == 'C') & ~flat, IA & (z == 'C') & ~flat)}
    K = list(comps)
    res, _ = person_bootstrap(df, comps, B_REPS, derived={'різниця: C пласко - A у руці': lambda r: r[K[1]] - r[K[0]]})
    L += [f'EER за положенням апарата в перевірочній сесії, {name}, протокол «без однієї умови»:',
          res.to_string(index=False, float_format=lambda v: f'{v:.1f}'), '']
(OUT / '09_surface_compliance.txt').write_text('\n'.join(L) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(L))
