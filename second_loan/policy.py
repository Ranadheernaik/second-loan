"""Choose the next loan amount and tenure.

The risk model says how likely this borrower is to fail at all. It cannot say how much more they could carry,
because lenders gave bigger loans only to people they already trusted. So the policy keeps 96 different beliefs
("worlds") about how repayment capacity grows, weights them to match the published default
rate, leans towards the gloomiest ones when the borrower's record is short, and picks the amount with the best
expected value.
"""
import itertools
import json
import math
from pathlib import Path
from .risk import default_chance

GAIN, LOSS = 0.05, 0.50          # the published scoring rule
EL_CAP = 0.04                    # expected loss at most 4% of the amount lent, on every single offer
MIN_LOAN = 500
FLOOR_SHARE = 0.5
TAIL = 0.10
CAUTION = (0.5, 0.25, 0.0)       # weight on the gloomiest tenth of beliefs after 1, 2, 3+ loans repaid on time

GROWTH = (1.6, 2.2, 3.0, 4.0)    # typical capacity as a multiple of the largest loan repaid well
SHARE = (0.12, 0.20, 0.30, 0.45) # typical share of monthly income free for the instalment
LATE = (0.5, 1.0, 1.8)           # how fast capacity falls per 30 days late
NOISE = (0.22, 0.40)             # how much people differ from the typical case
ACCEPT = (0.45, 0.60, 0.75)      # typical smallest acceptable offer, as a share of the request
ACCEPT_SD = 0.18
WORLDS = list(itertools.product(GROWTH, SHARE, LATE, NOISE))
_W = Path(__file__).resolve().parent.parent / 'models/world_weights.json'
WEIGHTS = json.loads(_W.read_text())['weights'] if _W.exists() else [1.0] * len(WORLDS)


def phi(z):
    return 0.5 * (1 + math.erf(z / 1.4142135623730951))


def grid(f):
    """Amounts worth considering: round figures up to the request, plus the request itself."""
    ask = f['ask']
    step = 100 if ask <= 3000 else 500 if ask <= 25000 else 1000 if ask <= 60000 else 5000 if ask <= 400000 else ask / 80
    pts = {ask} | {step * i for i in range(1, int(ask / step) + 1)}
    return sorted(x for x in pts if x >= min(MIN_LOAN, ask))


def base_chance(f):
    """Chance of not repaying whatever the amount. The rest is overstretch, which the worlds model through the amount.

    Part of the default chance is there whatever the loan size (job loss, illness, unwillingness). We cannot observe
    how much, so FLOOR_SHARE is an assumption.
    """
    floor = FLOOR_SHARE * default_chance(f, f['last'])
    if f['active']:                          # two loans at once: outside what the training data can tell us
        floor = max(floor, 0.45)
    if f['written_off']:
        floor = max(floor, 0.60)
    if f['late'] >= 30:
        floor = max(floor, 0.20)
    return floor


def log_capacity(f):
    """Log of the typical repayment capacity in each of the 48 growth/share/late combinations, in WORLDS order."""
    slow = [f['proven'] * math.exp(-k * max(0, f['late'] - 2) / 30) for k in LATE]
    months = min(f['tenure'], 12)
    out = []
    for g in GROWTH:
        for share in SHARE:
            by_income = share * f['income'] * months if f['income'] > 0 else f['proven']
            for h in slow:
                out.append(math.log(max(1.0, min(g * h, by_income) - 0.5 * f['owed'])))
    return out


def capacity_table(f, xs):
    """fail[w][i] = chance that a loan of xs[i] is not repaid, in world w."""
    floor = base_chance(f)
    logs = [math.log(x) for x in xs]
    return [[floor + (1 - floor) * phi((lx - lm) / sd) for lx in logs] for lm in log_capacity(f) for sd in NOISE]


def accept_chance(f, x, acc):
    if x >= f['ask']:
        return 1.0
    return sum(w * phi((x / f['ask'] - a) / ACCEPT_SD) for w, a in zip(acc, ACCEPT)) / sum(acc)


def accept_table(f, xs):
    return [[1.0 if x >= f['ask'] else phi((x / f['ask'] - a) / ACCEPT_SD) for x in xs] for a in ACCEPT]


def worlds_for(f, w_cap):
    """Worlds that agree about this borrower are merged, which usually leaves far fewer than 96 to evaluate."""
    merged = {}
    k = len(NOISE)
    for i, lm in enumerate(log_capacity(f)):
        for j, sd in enumerate(NOISE):
            merged[lm, sd] = merged.get((lm, sd), 0.0) + w_cap[i * k + j]
    s = sum(merged.values())
    return [(lm, sd, w / s) for (lm, sd), w in merged.items() if w > 0]


def caution_for(f):
    """The longer the clean record, the less we need to fear the gloomiest beliefs about this person."""
    return CAUTION[min(max(f['n_clean'], 1), len(CAUTION)) - 1]


def fail_chance(floor, worlds, x, caution=0.0, tail=TAIL):
    """(average over beliefs, cautious version). The cautious one gives extra weight to the gloomiest beliefs."""
    lx = math.log(x)
    rows = [(phi((lx - lm) / sd), w) for lm, sd, w in worlds]
    mean = sum(q * w for q, w in rows)
    left, worst = tail, 0.0
    if caution > 0:
        for q, w in sorted(rows, reverse=True):
            t = min(w, left)
            worst += q * t
            left -= t
            if left <= 1e-12:
                break
    up = lambda q: floor + (1 - floor) * q
    return up(mean), up((1 - caution) * mean + caution * worst / tail)


def choose_amount(f, w_cap=None, w_acc=None, caution=None, tail=TAIL):
    caution = caution_for(f) if caution is None else caution
    floor, worlds = base_chance(f), worlds_for(f, w_cap or WEIGHTS)
    acc = w_acc or [1.0] * len(ACCEPT)
    none = dict(amount=0.0, value=0.0, fail=floor, take=0.0)
    best = none
    if LOSS * floor > EL_CAP:
        return none
    for x in grid(f):
        q, careful = fail_chance(floor, worlds, x, caution, tail)
        if LOSS * q > EL_CAP:
            break                            # the chance of failure only rises with the amount
        t = accept_chance(f, x, acc)
        value = x * t * (GAIN * (1 - careful) - LOSS * careful)
        # The full request wins a close call: it is safe, and it is what the borrower asked for.
        if value > best['value'] or (x == f['ask'] and value > 0 and value >= 0.9 * best['value']):
            best = dict(amount=x, value=value, fail=q, take=t)
    return best


def curve(f, points=40):
    """Chance of not being repaid at each amount up to the request, for charts."""
    floor, worlds = base_chance(f), worlds_for(f, WEIGHTS)
    return [(round(f['ask'] * i / points), fail_chance(floor, worlds, f['ask'] * i / points)[0]) for i in range(1, points + 1)]


def choose_tenure(f, amount):
    """Keep the tenure asked for unless the instalment would pass 15% of income; then add months, at most double."""
    t = f['tenure']
    if amount <= 0:
        return 0
    if f['income'] > 0:
        while amount / t > 0.15 * f['income'] and t < min(2 * f['tenure'], max(12, f['tenure'])):
            t += 1
    return t


def ladder(f):
    return min(f['ask'], 2 * f['last'])


def risk_based(f):
    """Grade by default chance, then a fixed multiple per grade. Common industry practice."""
    p = default_chance(f, ladder(f))
    m = 2.0 if p < 0.04 else 1.5 if p < 0.06 else 1.0 if p < 0.08 else 0.0
    return min(f['ask'], math.floor(m * f['last'] / 100) * 100)
