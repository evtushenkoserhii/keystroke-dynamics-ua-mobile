"""Група С: сенсорні ознаки навколо натискань. Запускається там, де лежать
сенсорні файли набору (data/sensors/*.parquet, 389 МБ), тобто на машині автора.

Для кожного натискання літери (час натискання t_rel_ns, та сама шкала, що й у
сенсорів):
  фон  – медіана модуля кутової швидкості у вікні [−300; −100] мс до натискання
  пік  – максимум модуля у вікні [−20; +150] мс
Ознаки сесії:
  S_gyro_level     log медіани модуля кутової швидкості за сесію (рівень тремору)
  S_gyro_contrast  медіана log(пік / фон) за натисканнями – імпульс натискання
                   над фоном (пілот: ~10,8 на столі, 1,1–2,1 у руці)
  S_acc_contrast   те саме для модуля відхилення прискорення від медіани сесії
  S_tilt           медіана кута між віссю z апарата й вертикаллю, градуси
                   (0 – лежить екраном догори)
Сесії без гіроскопа отримують пропуск у гіроскопних ознаках, не нуль:
gyro_samples = 0 – це відсутність давача, а не нерухомість (quality.md §2).
"""
import numpy as np, pandas as pd
from common import *

pr, s = load(); t = transcription(s)
ks = pd.read_csv(DS / 'data/features/keystrokes.csv.gz')
ks = ks[ks.session_id.isin(t.index) & (ks.key_class == 'LETTER')]
SDIR = DS / 'data/sensors'
MS = 1_000_000


def contrast(ts, mag, presses):
    out = []
    for p in presses:
        b0, b1 = np.searchsorted(ts, [p - 300 * MS, p - 100 * MS])
        k0, k1 = np.searchsorted(ts, [p - 20 * MS, p + 150 * MS])
        if b1 - b0 < 5 or k1 - k0 < 5:
            continue
        base = np.median(mag[b0:b1])
        out.append(np.log(max(mag[k0:k1].max(), 1e-6) / max(base, 1e-6)))
    return float(np.median(out)) if out else np.nan


rows = []
for sid in t.index:
    f = {'session_id': sid, 'S_gyro_level': np.nan, 'S_gyro_contrast': np.nan,
         'S_acc_contrast': np.nan, 'S_tilt': np.nan}
    path = SDIR / f'{sid}.parquet'
    if path.exists():
        d = pd.read_parquet(path, columns=['sensor_name', 't_rel_ns', 'x', 'y', 'z'])
        presses = np.sort(ks.loc[ks.session_id == sid, 't_rel_ns'].to_numpy())
        g = d[d.sensor_name == 'gyroscope'].sort_values('t_rel_ns')
        if len(g) > 50:
            mag = np.sqrt(g.x ** 2 + g.y ** 2 + g.z ** 2).to_numpy()
            f['S_gyro_level'] = float(np.log(max(np.median(mag), 1e-6)))
            f['S_gyro_contrast'] = contrast(g.t_rel_ns.to_numpy(), mag, presses)
        a = d[d.sensor_name == 'accelerometer'].sort_values('t_rel_ns')
        if len(a) > 50:
            A = a[['x', 'y', 'z']].to_numpy()
            dev = np.linalg.norm(A - np.median(A, axis=0), axis=1)
            f['S_acc_contrast'] = contrast(a.t_rel_ns.to_numpy(), dev, presses)
            gvec = np.median(A, axis=0)
            f['S_tilt'] = float(np.degrees(np.arccos(np.clip(gvec[2] / np.linalg.norm(gvec), -1, 1))))
    rows.append(f)

S = pd.DataFrame(rows).set_index('session_id')
S.to_csv(OUT / 'sensor_features.csv', float_format='%.6g', lineterminator='\n')
S2 = S.join(t[['cond', 'motion_active_fraction']])
S2['still'] = np.where(S2.motion_active_fraction < 0.10, 'нерухомо',
                       np.where(S2.motion_active_fraction >= 0.20, 'рухомо', 'гранично/невідомо'))
with open(OUT / '08_sensor_features.txt', 'w', encoding='utf-8', newline='\n') as fh:
    print(f'Сесій: {len(S)}; без гіроскопних ознак: {S.S_gyro_contrast.isna().sum()}; '
          f'без акселерометрних: {S.S_acc_contrast.isna().sum()}\n', file=fh)
    print('Медіани за умовою та виміряною нерухомістю (контраст – у разах, exp медіани log):', file=fh)
    tab = S2.groupby(['cond', 'still']).agg(n=('S_tilt', 'size'),
                                            gyro_contrast=('S_gyro_contrast', lambda v: np.exp(np.nanmedian(v))),
                                            acc_contrast=('S_acc_contrast', lambda v: np.exp(np.nanmedian(v))),
                                            tilt_deg=('S_tilt', 'median'))
    print(tab.round(2).to_string(), file=fh)
print((OUT / '08_sensor_features.txt').read_text(encoding='utf-8'))
