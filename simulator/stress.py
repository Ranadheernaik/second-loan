"""Test the policy in 120 randomly drawn markets instead of six hand-picked ones. Usage: python simulator/stress.py

The strength of the caution was set by judgment after looking at results like these, so this is a stress test and not an
independent proof. The two halves are printed only to show how much the averages move between sets of markets.
"""
import json, math, random, sys
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from second_loan import policy as P
from second_loan.risk import facts
from simulator.world import lender_default_rate, outcome, people, truth

BORROWERS, MARKETS = 1200, 120
SETTINGS = [('Decline everyone', None), ('Risk-based grades', None), ('No extra caution', 0.0), ('Same caution for everyone', 0.5),
            ('Caution eases with record (shipped)', None)]
SHIPPED = SETTINGS[-1][0]
BANDS = [('Under 10% default', 0, .10), ('10% to 20%', .10, .20), ('Over 20%', .20, 1.01)]
FS = [facts(b) for b in people(BORROWERS, 4242)]


def draw(i):
    r = random.Random(9000 + i)
    u = lambda a, b: math.exp(r.uniform(math.log(a), math.log(b)))
    w = dict(growth=None if r.random() < 0.12 else u(1.3, 4.5), share=u(0.12, 0.60), late=r.uniform(0.1, 1.6),
             noise=r.uniform(0.15, 0.55), accept=r.uniform(0.40, 0.85), link=r.choice([0, 0, 0.3]))
    return w, r.uniform(0.005, 0.06)


def offers(setting):
    name, c = setting
    if name == 'Decline everyone':
        return [0] * len(FS)
    if name == 'Risk-based grades':
        return [P.risk_based(f) for f in FS]
    return [P.choose_amount(f, caution=c)['amount'] for f in FS]


def main():
    with Pool(4) as pool:
        plans = dict(zip([n for n, _ in SETTINGS], pool.map(offers, SETTINGS)))
    rows = []
    for i in range(MARKETS):
        w, never = draw(i)
        r = random.Random(i)
        ts = [truth(f, w, r, never) for f in FS]
        base = sum(outcome(P.ladder(f), t)[1] for f, t in zip(FS, ts))
        best = sum(outcome(t['repays_up_to'], t)[1] for t in ts)
        rows.append(dict(rate=lender_default_rate(FS, w, never), scores={
            n: 100 * max(0, min(1, (sum(outcome(x, t)[1] for x, t in zip(o, ts)) - base) / (best - base))) for n, o in plans.items()}))
    mean = lambda v: sum(v) / len(v) if v else None
    out = dict(borrowers=BORROWERS, markets=MARKETS, bands={}, halves={}, worst_against_declining={}, offered={}, size={})
    for b, lo, hi in BANDS:
        sel = [x for x in rows if lo <= x['rate'] < hi]
        out['bands'][b] = dict(n=len(sel), scores={n: mean([x['scores'][n] for x in sel]) for n in plans})
    for h, part in (('markets_1_to_60', rows[:60]), ('markets_61_to_120', rows[60:])):
        out['halves'][h] = {n: mean([x['scores'][n] for x in part]) for n in plans}
    for n, o in plans.items():
        out['worst_against_declining'][n] = min(x['scores'][n] - x['scores']['Decline everyone'] for x in rows)
        out['offered'][n] = mean([float(x > 0) for x in o])
        out['size'][n] = sum(o) / sum(f['ask'] for f in FS)
    out['beats_ladder_in'] = sum(x['scores'][SHIPPED] > 0 for x in rows)
    (ROOT / 'report/stress.json').write_text(json.dumps(out, indent=1))
    print('%-36s' % 'policy', *['%s (%d)' % (b, v['n']) for b, v in out['bands'].items()], 'first-half second-half worst offered size', sep='  ')
    for n in plans:
        print('%-36s' % n, *['%10.1f' % v['scores'][n] for v in out['bands'].values()], '%10.1f %10.1f' % (out['halves']['markets_1_to_60'][n], out['halves']['markets_61_to_120'][n]),
              '%6.1f %5.2f %5.2f' % (out['worst_against_declining'][n], out['offered'][n], out['size'][n]))


if __name__ == '__main__':
    main()
