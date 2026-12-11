"""Описувач KDUA-Mobile: числа для Data description і технічної валідації.

Читає лише опублікований набір (тека dataset/ або KDUA_DATASET), нічого не бере з
результатів Статті 4, щоб описувач відтворювався з даних, які він описує.

Виводи: results/01_*.csv, results/01_technical_validation.txt
"""
import json, os
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parents[1]
DS = Path(os.environ.get('KDUA_DATASET', HERE.parent / 'dataset'))
OUT = HERE / 'results'; OUT.mkdir(exist_ok=True)
REF = {'d_f3bbcafe5e0a', 'd_f41461b5266d'}   # еталонні апарати дослідника

s = pd.read_csv(DS / 'data/sessions.csv')
p = pd.read_csv(DS / 'data/participants.csv')
d = pd.read_csv(DS / 'data/devices.csv')
lines = []
say = lambda *a: lines.append(' '.join(str(x) for x in a))

# 1. Обсяг набору -------------------------------------------------------------
ke = pd.read_csv(DS / 'data/key_events.csv.gz', usecols=['session_id'])
say('## 1. Volume')
say('sessions', len(s), '| participant records', len(p), '| persons', p.person_id.nunique(),
    '| devices', d.device_id.nunique(), '| models', d.model.nunique(),
    '| key events', len(ke), '| sensor samples (sessions.csv)', int(s.sensor_sample_count.sum()))
say('android releases', sorted(d.android_release.astype(str).unique(), key=lambda v: float(v)))
say('tasks', s.task_code.value_counts().to_dict())

# 2. Структура «люди × апарати» ------------------------------------------------
pp = p.groupby('device_id').person_id.nunique()
dd = p.groupby('person_id').device_id.nunique()
shared = pp[pp >= 2]
pairs = int((shared * (shared - 1) / 2).sum())
say('\n## 2. Person x device structure')
say('devices with >=2 persons', len(shared), '| unordered pairs of different persons on the same device', pairs,
    '| of them on the two reference devices', int((shared[shared.index.isin(REF)] * (shared[shared.index.isin(REF)] - 1) / 2).sum()))
say('persons with 2 devices', int((dd >= 2).sum()), '| max devices per person', int(dd.max()))
say('own device records', int((p.own_device == 'own').sum()), '| borrowed', int((p.own_device == 'borrowed').sum()))
say('age groups (records)', p.age_group.value_counts().to_dict())
say('age groups (persons)', p.drop_duplicates('person_id').age_group.value_counts().to_dict())
p[['person_id', 'device_id', 'own_device']].to_csv(OUT / '01_incidence.csv', index=False)

# 3. Умова набору: протокол проти виміряного -----------------------------------
def cond_of(r):
    if r.hold_style == 'on_surface':
        return 'C'
    return 'B' if r.posture == 'standing' else 'A'

t = s[(s.task_code == 'transcribe_ua') & s.guided_step.between(2, 6)].copy()
t['cond'] = t.apply(cond_of, axis=1)

def tilt_of(sid):
    path = DS / 'data/sensors' / f'{sid}.parquet'
    if not path.exists():
        return np.nan
    a = pd.read_parquet(path, columns=['sensor_name', 'x', 'y', 'z'])
    a = a[a.sensor_name == 'accelerometer']
    if len(a) <= 50:
        return np.nan
    g = np.median(a[['x', 'y', 'z']].to_numpy(), axis=0)
    return float(np.degrees(np.arccos(np.clip(g[2] / np.linalg.norm(g), -1, 1))))

t['tilt_deg'] = [tilt_of(sid) for sid in t.session_id]
t[['session_id', 'participant_id', 'device_id', 'guided_step', 'cond', 'tilt_deg',
   'motion_active_fraction']].to_csv(OUT / '01_conditions.csv', index=False)
rows = []
for c in 'ABC':
    x = t[t.cond == c]
    maf = x.motion_active_fraction
    rows.append(dict(condition=c, sessions=len(x),
                     with_tilt=int(x.tilt_deg.notna().sum()), flat_lt10=int((x.tilt_deg < 10).sum()),
                     median_tilt=round(float(x.tilt_deg.median()), 1),
                     with_gyro=int(maf.notna().sum()), still_lt010=int((maf < 0.10).sum()),
                     borderline=int(maf.between(0.10, 0.20, inclusive='left').sum()),
                     moving_ge020=int((maf >= 0.20).sum()),
                     median_maf=round(float(maf.median()), 3)))
C = pd.DataFrame(rows)
C.to_csv(OUT / '01_compliance.csv', index=False)
say('\n## 3. Typing condition: as assigned (protocol) vs as measured')
say('flat = tilt < 10 deg (median accelerometer vector); still = motion_active_fraction < 0.10')
say(C.to_string(index=False))
xc = t[(t.cond == 'C') & t.tilt_deg.notna() & t.motion_active_fraction.notna()]
say('C sessions with both measures', len(xc), '| flat but not still', int(((xc.tilt_deg < 10) & (xc.motion_active_fraction >= 0.10)).sum()),
    '| median maf of flat-but-not-still', round(float(xc[(xc.tilt_deg < 10) & (xc.motion_active_fraction >= 0.10)].motion_active_fraction.median()), 3))

# 4. Досягнута частота давачів -------------------------------------------------
q = []
for _, r in s.iterrows():
    for e in json.loads(r.quality) if isinstance(r.quality, str) else []:
        q.append(dict(sensor=e['sensor'], hz=e['actual_hz'], gap=e['max_gap_ms']))
Q = pd.DataFrame(q)
R = Q.groupby('sensor').agg(sessions=('hz', 'size'), median_hz=('hz', 'median'),
                            p10=('hz', lambda v: v.quantile(.1)), p90=('hz', lambda v: v.quantile(.9)),
                            median_gap_ms=('gap', 'median'), p95_gap_ms=('gap', lambda v: v.quantile(.95))).round(1)
R.to_csv(OUT / '01_sampling_rates.csv')
say('\n## 4. Achieved sampling rates (requested 200 Hz)')
say(R.to_string())

txt = '\n'.join(lines) + '\n'
(OUT / '01_technical_validation.txt').write_text(txt, encoding='utf-8')
print(txt)
