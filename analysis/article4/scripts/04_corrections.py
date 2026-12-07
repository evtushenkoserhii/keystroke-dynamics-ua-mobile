"""Поведінка виправлення: частка Backspace за завданням і її індивідуальність (ICC(1))."""
import numpy as np, pandas as pd
from common import *

pr, s = load()
ks = pd.read_csv(DS / 'data/features/keystrokes.csv.gz')
bs = ks.assign(b=ks.key_class.eq('BACKSPACE')).groupby('session_id').b.mean()
g = s[s.guided_step.between(2, 6)].copy(); g['bs'] = bs.reindex(g.index)
with open(OUT / '04_corrections.txt', 'w', encoding='utf-8', newline='\n') as f:
    print('Частка натискань Backspace за завданням (медіана, квартилі):', file=f)
    print(g.groupby('task_code').bs.describe(percentiles=[.25, .5, .75])[['count', '25%', '50%', '75%']].round(3).to_string(), file=f)
    t = g[g.task_code == 'transcribe_ua']; grp = t.groupby('participant_id').bs
    k = grp.size().mean(); msb = grp.mean().var() * k; msw = grp.var().mean()
    print(f'\nICC(1) частки Backspace, транскрипція, за записами: {(msb - msw) / (msb + (k - 1) * msw):.2f} (k = {k:.2f})', file=f)
print((OUT / '04_corrections.txt').read_text(encoding='utf-8'))
