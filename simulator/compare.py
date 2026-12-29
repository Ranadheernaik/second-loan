"""Compare the policies in six worlds, and show what selection bias does. Usage: python simulator/compare.py"""
import json, math, random, sys
from multiprocessing import Pool
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from second_loan import policy as P
from second_loan.risk import facts
from simulator.world import WORLDS, lender_default_rate, outcome, people, truth

ROUNDS, PER_ROUND, SEEDS = 10, 300, 3
NAMES = ['Decline everyone', 'Fixed ladder', 'Risk-based grades', 'Value-based (shipped)', 'Value-based, learning']


class Learner:
    """Same policy, but each repaid, defaulted or refused offer shifts belief between the worlds.

    Refusals only teach us about acceptance: we never learn whether someone we declined would have repaid.
    Every fifth offer uses one sampled belief instead of the average (Thompson sampling), so it keeps exploring.
    """
    def __init__(self, seed):
        self.cap = [math.log(w) for w in P.WEIGHTS]
        self.acc = [0.0] * len(P.ACCEPT)
        self.r = random.Random(seed)
        self.seen = []

    @staticmethod
    def norm(l):
        m = max(l)
        w = [math.exp(v - m) for v in l]
        s = sum(w)
        return [v / s for v in w]

    def offer(self, f):
        cap = self.norm(self.cap)
        # Never drop a belief completely: 10% always stays with the starting weights.
        cap = [0.9 * a + 0.1 * b for a, b in zip(cap, P.WEIGHTS)]
        if self.r.random() < 0.2:
            i = self.r.choices(range(len(cap)), cap)[0]
            cap = [float(j == i) for j in range(len(cap))]
        return P.choose_amount(f, cap, self.norm(self.acc))['amount']

    def note(self, f, x, what):
        if x > 0:
            self.seen.append((f, x, what))

    def learn(self):
        for f, x, what in self.seen:
            for i, row in enumerate(P.accept_table(f, [x])):
                self.acc[i] += 0.5 * math.log(max(1e-3, row[0] if what != 'left' else 1 - row[0]))
            if what != 'left':
                for i, row in enumerate(P.capacity_table(f, [x])):
                    self.cap[i] += 0.5 * math.log(max(1e-3, row[0] if what == 'defaulted' else 1 - row[0]))
        self.seen = []


def summarise(rows, base, best):
    """rows: (offer, outcome, profit, asked)"""
    lent = sum(x for x, o, _, _ in rows if o in ('repaid', 'defaulted'))
    bad = sum(x for x, o, _, _ in rows if o == 'defaulted')
    n = len(rows)
    pr = sum(p for _, _, p, _ in rows)
    return dict(score=100 * max(0, min(1, (pr - base) / (best - base))), profit_per_100=100 * pr / n,
                expected_loss=0.5 * bad / lent if lent else 0.0, offered=sum(x > 0 for x, *_ in rows) / n,
                accepted=sum(o in ('repaid', 'defaulted') for _, o, _, _ in rows) / n,
                defaulted=sum(o == 'defaulted' for _, o, _, _ in rows) / n)


def one_world(item):
    out = {}
    cache = {}
    for wn, w in [item]:
        data = {k: [] for k in NAMES}
        base = best = 0.0
        late = []
        for s in range(SEEDS):
            fs = [facts(b) for b in people(ROUNDS * PER_ROUND, 100 + s)]
            r = random.Random(500 + s)
            L = Learner(s)
            for i, f in enumerate(fs):
                t = truth(f, w, r)
                if (s, i) not in cache:
                    cache[s, i] = (0, P.ladder(f), P.risk_based(f), P.choose_amount(f)['amount'])
                xl = L.offer(f)
                for k, x in zip(NAMES, cache[s, i] + (xl,)):
                    o, p = outcome(x, t)
                    data[k].append((x, o, p, f['ask']))
                L.note(f, xl, o)
                base += outcome(P.ladder(f), t)[1]
                best += outcome(t['repays_up_to'] if t['repays_up_to'] >= t['accepts_from'] else 0, t)[1]
                if (i + 1) % PER_ROUND == 0:
                    L.learn()
        out[wn] = {k: summarise(v, base, best) for k, v in data.items()}
        for k in NAMES[3:]:   # second half only, once learning has had time to work
            v = data[k]
            half = [v[s * ROUNDS * PER_ROUND + i] for s in range(SEEDS) for i in range(ROUNDS * PER_ROUND // 2, ROUNDS * PER_ROUND)]
            out[wn][k]['second_half_profit_per_100'] = 100 * sum(p for _, _, p, _ in half) / len(half)
    return out


def policies():
    with Pool(4) as pool:
        return {k: v for part in pool.map(one_world, WORLDS.items(), chunksize=1) for k, v in part.items()}


def selection_bias(n=20000):
    """A lender who privately senses who is strong gives them more. Compare what its books show with the truth."""
    w = WORLDS['Base case']
    r = random.Random(77)
    books, everyone = {}, {}
    for f in map(facts, people(n, 900)):
        t = truth(f, w, r)
        if f['active'] or f['written_off'] or f['late'] > 15:
            continue
        strength = math.log(max(t['repays_up_to'], 300) / f['last'])      # the lender sees a noisy version of this
        m = min((1.0, 1.5, 2.0, 2.5), key=lambda v: abs(math.log(v) + 0.55 - strength - r.gauss(0, 0.35)))
        for v in (1.0, 1.5, 2.0, 2.5):
            everyone.setdefault(v, []).append(v * f['last'] > t['repays_up_to'])
        if strength + r.gauss(0, 0.5) > -0.3:
            books.setdefault(m, []).append(m * f['last'] > t['repays_up_to'])
    return {str(v): dict(in_the_books=sum(books[v]) / len(books[v]), n=len(books[v]), true_for_everyone=sum(everyone[v]) / len(everyone[v]))
            for v in (1.0, 1.5, 2.0, 2.5)}


def main():
    fs = [facts(b) for b in people(4000, 3)]
    res = dict(cautious_lender_default_rate={k: lender_default_rate(fs, w, None) for k, w in WORLDS.items()},
               policies=policies(), selection_bias=selection_bias())
    (ROOT / 'report/simulation.json').write_text(json.dumps(res, indent=1))
    for wn, r in res['policies'].items():
        print('\n%s (cautious lender default rate %.1f%%)' % (wn, 100 * res['cautious_lender_default_rate'][wn]))
        for k, v in r.items():
            print('  %-24s score %5.1f  profit/100 %8.0f  EL %4.1f%%  offered %3.0f%%  accepted %3.0f%%  %s' % (
                k, v['score'], v['profit_per_100'], 100 * v['expected_loss'], 100 * v['offered'], 100 * v['accepted'],
                '2nd half %.0f' % v['second_half_profit_per_100'] if 'second_half_profit_per_100' in v else ''))
    print(json.dumps(res['selection_bias'], indent=1))


if __name__ == '__main__':
    main()
