"""Перевірка «Таблиці Статті 4.md» проти джерел (results/*.txt, dataset/docs/*.md).

1. Кожна трійка «значення [нижня; верхня]» має знайтися в джерелах ПОСПІЛЬ, тобто в
   одному рядку тієї самої таблиці результатів, а не трьома числами з різних місць.
2. Кожне окреме десяткове число поза трійками має знайтися в джерелах (з точністю
   запису джерела, з округленням до кількості знаків таблиці).
Кома ↔ крапка, «−» ↔ «-», знак «+» ігнорується.
"""
import re
from common import OUT, DS

tables = (OUT.parent / 'Таблиці Статті 4.md').read_text(encoding='utf-8')
src = '\n'.join(p.read_text(encoding='utf-8') for p in sorted(OUT.glob('*.txt')))
src += '\n' + '\n'.join(p.read_text(encoding='utf-8') for p in sorted((DS / 'docs').glob('*.md')))
num = r'[−+-]?\d+[.,]\d+'
norm = lambda t: float(t.replace('−', '-').replace('+', '').replace(',', '.'))
dec = lambda t: len(re.split(r'[.,]', t)[1])
# послідовності чисел у кожному рядку джерел
seqs = [[(float(x.replace('+', '')), len(x.split('.')[1])) for x in re.findall(r'[+-]?\d+\.\d+', line)]
        for line in src.splitlines()]
flat = [x for sq in seqs for x in sq]


def match(v, d, h, hd):
    return hd >= d and abs(round(h, d) - v) < 1e-9


def triple_ok(t):
    v = [(norm(x), dec(x)) for x in t]
    for sq in seqs:
        for i in range(len(sq) - 2):
            if all(match(v[k][0], v[k][1], *sq[i + k]) for k in range(3)):
                return True
    return False


bad, n3, n1 = [], 0, 0
for line in tables.splitlines():
    rest = line
    for m in re.finditer(rf'({num}) \[({num}); ({num})\]', line):
        n3 += 1
        if not triple_ok(m.groups()):
            bad.append(('трійка', m.group(), line.strip()[:80]))
        rest = rest.replace(m.group(), ' ')
    rest = re.sub(r'\d{2}\.\d{2}(?:[.–]\d{2}\.\d{2})*(?:\.\d{4})?', ' ', rest)   # дати, не числа
    for m in re.finditer(num, rest):
        n1 += 1
        v, d = norm(m.group()), dec(m.group())
        if not any(match(v, d, *h) for h in flat):
            bad.append(('число', m.group(), line.strip()[:80]))
out = [f'Трійок «значення [інтервал]»: {n3}; окремих чисел: {n1}; не підтверджено джерелами: {len(bad)}']
out += [f'  {k}: {a}   ← {b}' for k, a, b in bad]
(OUT / '17_check_tables.txt').write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')
print('\n'.join(out))
