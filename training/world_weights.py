"""Weight the policy's 96 beliefs so that, together, they reproduce the published Indian default rate.

Of all weightings whose average default rate for a cautious lender is 6.4%, take the one closest to equal weights
(maximum entropy). No belief is dropped, and nothing here is fitted to our own test cases.
"""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from second_loan import policy
from second_loan.risk import facts
from simulator.world import cautious_lender, people

TARGET = 0.064


def main():
    fs = [f for f in map(facts, people(1500, seed=11)) if cautious_lender(f) > 0]
    tot = [0.0] * len(policy.WORLDS)
    for f in fs:
        for i, row in enumerate(policy.capacity_table(f, [cautious_lender(f)])):
            tot[i] += row[0]
    rates = [t / len(fs) for t in tot]
    a, b = 0.0, 500.0
    for _ in range(60):
        k = (a + b) / 2
        w = [math.exp(-k * r) for r in rates]
        mean = sum(x * r for x, r in zip(w, rates)) / sum(w)
        a, b = (k, b) if mean > TARGET else (a, k)
    s = sum(w)
    w = [v / s for v in w]
    (ROOT / 'models/world_weights.json').write_text(json.dumps(dict(
        weights=[round(v, 6) for v in w], default_rate_by_world=[round(r, 4) for r in rates],
        mixture_rate=round(sum(a * b for a, b in zip(w, rates)), 4)), indent=1))
    print('mixture default rate at cautious amounts', sum(a * b for a, b in zip(w, rates)), 'worlds', min(rates), max(rates))


if __name__ == '__main__':
    main()
