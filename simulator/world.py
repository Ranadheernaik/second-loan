"""Synthetic returning borrowers and how they respond to an offer. Nobody here is real.

Public numbers used
  * 6.4% of fintech personal loans up to Rs 50,000 were in default in March 2026 (RBI Financial Stability Report, June 2026)
  * age mix of fintech borrowers and an average exposure of Rs 11,000 on loans up to Rs 1 lakh (CRIF High Mark, June 2026)
Everything else (income, how capacity grows, who walks away) is an assumption, which is why there are six worlds.
"""
import datetime as dt
import math
import random

AGES = (['18-24'] * 23 + ['25-34'] * 43 + ['35-44'] * 19 + ['45-54'] * 11 + ['55+'] * 4)

# growth: typical capacity as a multiple of the best repaid loan. share: monthly income free for instalments.
# never: scales the chance of not repaying any loan. accept: typical smallest acceptable share of the request.
# link: how much stronger borrowers also expect more.
WORLDS = {
    'Base case':             dict(growth=2.8, share=0.36, late=1.0, noise=0.30, accept=0.58, link=0.0),
    'Tight budgets':         dict(growth=1.7, share=0.14, late=1.4, noise=0.30, accept=0.58, link=0.0),
    'Strong growers':        dict(growth=4.0, share=0.50, late=0.6, noise=0.30, accept=0.60, link=0.0),
    'Picky customers':       dict(growth=2.8, share=0.30, late=1.0, noise=0.30, accept=0.78, link=0.3),
    'Lateness means little': dict(growth=2.4, share=0.30, late=0.1, noise=0.45, accept=0.55, link=0.0),
    'History misleads':      dict(growth=None, share=0.40, late=0.5, noise=0.50, accept=0.60, link=0.0),
}
NEVER = 0.03   # chance a clean borrower repays no new loan at all


def round_to(x, step):
    return int(max(step, round(x / step) * step))


def people(n, seed):
    """Returning borrowers in the published schema, without a truth block."""
    r = random.Random(seed)
    out = []
    for i in range(n):
        steady = r.gauss(0, 1)                                    # hidden habit, shows up only as days late
        income = round_to(math.exp(r.gauss(math.log(22000), 0.5)), 500)
        k = r.choices([1, 2, 3, 4], [50, 28, 14, 8])[0]
        amt = round_to(min(20000, math.exp(r.gauss(math.log(5000), 0.55))), 500)
        day = dt.date(2026, 11, 20) - dt.timedelta(days=r.randint(0, 60))
        loans = []
        spans = []
        for j in range(k):
            ten = r.choice([2, 3, 3, 4, 6]) if j == 0 else r.choice([3, 4, 6, 6, 9])
            late = 0 if r.random() < 1 / (1 + math.exp(-0.5 - 1.1 * steady)) else int(min(120, r.expovariate(1 / (9 * math.exp(-0.5 * steady)))) + 1)
            spans.append((amt, ten, late))
            amt = round_to(min(80000, amt * r.uniform(1.0, 2.0)), 500)
        for amount, ten, late in reversed(spans):
            start = day - dt.timedelta(days=int(ten * 30.4) + late)
            loans.insert(0, dict(amount=amount, tenure_months=ten, disbursed_on=start.isoformat(), closed_on=day.isoformat(),
                                 max_days_late=late, status='closed'))
            day = start - dt.timedelta(days=r.randint(5, 60))
        if r.random() < 0.12:
            loans.append(dict(amount=round_to(loans[-1]['amount'] * r.uniform(.6, 1.6), 500), tenure_months=6,
                              disbursed_on=(dt.date(2026, 11, 20) - dt.timedelta(days=r.randint(0, 40))).isoformat(),
                              closed_on=None, max_days_late=0 if steady > -0.5 else r.randint(0, 20), status='active'))
        elif len(loans) > 1 and r.random() < 0.04:
            loans[0].update(status='written_off', closed_on=None, max_days_late=r.randint(90, 180))
        last = [l for l in loans if l['status'] == 'closed'][-1]['amount']
        ask = round_to(last * math.exp(r.gauss(math.log(2.0), 0.45)), 500)
        first = dt.date.fromisoformat(loans[0]['disbursed_on'])
        out.append(dict(case_id='P%05d' % i,
                        profile=dict(age_band=r.choice(AGES), city_tier=r.choices([1, 2, 3, 4], [30, 26, 26, 18])[0],
                                     months_on_app=(dt.date(2026, 12, 1) - first).days // 30, declared_income=income),
                        history=loans, request=dict(amount=ask, tenure_months=r.choice([3, 4, 6, 6, 9, 12]))))
    return out


def cautious_lender(f):
    """Stand-in for today's lenders, whose approved loans are what the published default rate describes."""
    if f['active'] or f['written_off'] or f['late'] > 15:
        return 0
    return min(f['ask'], 1.25 * f['last'], 0.3 * f['income'] * f['tenure'])


def truth(f, w, r, never=None):
    """Hidden answer for one borrower: the most they would repay and the least they would accept."""
    p = NEVER if never is None else never
    odds = p / (1 - p) * math.exp(0.9 * min(1, max(0, f['late'] - 2) / 13) + 0.8 * (f['late'] >= 30)
                                  + 2.6 * f['active'] + 3.0 * f['written_off'])
    e = r.gauss(0, 1)
    g = w['growth'] or math.exp(r.uniform(math.log(0.6), math.log(5)))
    cap = min(g * f['proven'] * math.exp(-w['late'] * max(0, f['late'] - 2) / 30),
              w['share'] * f['income'] * min(12, f['tenure'])) * math.exp(w['noise'] * e) - 0.5 * f['owed']
    if r.random() < odds / (1 + odds):
        cap = 0
    a = min(1, max(0.15, r.gauss(w['accept'] + 0.2 * w['link'] * e, 0.17)))
    return dict(repays_up_to=int(max(0, cap) // 100 * 100), accepts_from=max(100, int(a * f['ask'] // 100 * 100)))


def outcome(x, t):
    """Published scoring rule."""
    if x <= 0 or x < t['accepts_from']:
        return 'left' if x > 0 else 'declined', 0.0
    return ('repaid', 0.05 * x) if x <= t['repays_up_to'] else ('defaulted', -0.5 * x)


def lender_default_rate(fs, w, never, seed=5):
    r = random.Random(seed)
    res = [outcome(cautious_lender(f), truth(f, w, r, never))[0] for f in fs]
    return res.count('defaulted') / max(1, res.count('defaulted') + res.count('repaid'))
