"""Choose the next loan amount and tenure.

The risk model says how likely this borrower is to fail at all. It cannot say how much more they could carry,
because lenders gave bigger loans only to people they already trusted. So the policy keeps 96 different beliefs
("worlds") about how repayment capacity grows, weights them by how well
they explain the published default rate, averages over them, and picks the amount with the best expected value.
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


def capacity_table(f, xs):
    """fail[w][i] = chance that a loan of xs[i] is not repaid, in world w."""
    # Part of the default chance is there whatever the amount (job loss, illness, unwillingness); the rest is
    # overstretch, which the worlds below model through the amount. We cannot observe the split.
    floor = FLOOR_SHARE * default_chance(f, f['last'])
    if f['active']:                          # two loans at once: outside what the training data can tell us
        floor = max(floor, 0.45)
    if f['written_off']:
        floor = max(floor, 0.60)
    if f['late'] >= 30:
        floor = max(floor, 0.20)
    table = []
    for g, share, k, sd in WORLDS:
        by_history = g * f['proven'] * math.exp(-k * max(0, f['late'] - 2) / 30)
        by_income = share * f['income'] * min(f['tenure'], 12) if f['income'] > 0 else f['proven']
        med = max(1.0, min(by_history, by_income) - 0.5 * f['owed'])
        lm = math.log(med)
        table.append([floor + (1 - floor) * phi((math.log(x) - lm) / sd) for x in xs])
    return table


def accept_table(f, xs):
    return [[1.0 if x >= f['ask'] else phi((x / f['ask'] - a) / ACCEPT_SD) for x in xs] for a in ACCEPT]


def mix(table, weights):
    s = sum(weights)
    return [sum(w * row[i] for w, row in zip(weights, table)) / s for i in range(len(table[0]))]


def choose_amount(f, w_cap=None, w_acc=None):
    xs = grid(f)
    fail = mix(capacity_table(f, xs), w_cap or WEIGHTS)
    take = mix(accept_table(f, xs), w_acc or [1.0] * len(ACCEPT))
    best = (0.0, 0.0, fail[0], 0.0)
    for x, q, t in zip(xs, fail, take):
        value = x * t * (GAIN * (1 - q) - LOSS * q)
        if LOSS * q <= EL_CAP and value > best[1]:
            best = (x, value, q, t)
    # Close call: give the borrower what they asked for if that is safe and worth nearly as much.
    full = xs[-1] * (GAIN * (1 - fail[-1]) - LOSS * fail[-1])
    if LOSS * fail[-1] <= EL_CAP and full >= 0.9 * best[1]:
        best = (xs[-1], full, fail[-1], 1.0)
    return dict(amount=best[0], value=best[1], fail=best[2], take=best[3], xs=xs, fails=fail, takes=take)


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
