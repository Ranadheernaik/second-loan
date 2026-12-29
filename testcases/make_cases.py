"""Generate testcases/borrowers.jsonl. Usage: python testcases/make_cases.py

The truth comes from a written story for each family, not from our policy, so our own policy gets some wrong.
"""
import datetime as dt
import json, math, random
from pathlib import Path

R = random.Random(20261229)
AGES = ['18-24'] * 23 + ['25-34'] * 43 + ['35-44'] * 19 + ['45-54'] * 11 + ['55+'] * 4


def r500(x): return int(max(500, round(x / 500) * 500))


def history(spans, active=None):
    """spans: oldest first, (amount, tenure, days late, status)."""
    day = dt.date(2026, 11, 28) - dt.timedelta(days=R.randint(0, 50))
    out = []
    for amount, ten, late, status in reversed(spans):
        start = day - dt.timedelta(days=round(ten * 30.4) + (late if status == 'closed' else 100))
        out.insert(0, dict(amount=amount, tenure_months=ten, disbursed_on=start.isoformat(),
                           closed_on=day.isoformat() if status == 'closed' else None, max_days_late=late, status=status))
        day = start - dt.timedelta(days=R.randint(6, 45))
    if active:
        out.append(dict(amount=active[0], tenure_months=active[1], disbursed_on=(dt.date(2026, 12, 1) - dt.timedelta(days=R.randint(5, 40))).isoformat(),
                        closed_on=None, max_days_late=active[2], status='active'))
    return out


def ok(a, t, late=None): return (a, t, R.choice([0, 0, 0, 1, 2]) if late is None else late, 'closed')


def case(kind):
    first = r500(math.exp(R.gauss(math.log(5000), .4)))
    ten = R.choice([3, 4, 6, 6, 9])
    act = None
    if kind == 'clean but stretched':          # spotless record, income too small for double the loan
        first = r500(R.uniform(6000, 12000)); spans = [ok(first, 6)]
        ten = R.choice([3, 3, 4]); room = first * R.uniform(1.0, 1.55); income = room / (ten * .30); ask = first * R.uniform(2.0, 3.0)
        cap, acc = room, R.uniform(.35, .6)
    elif kind == 'proven and picky':           # two to four good loans, will walk away from a timid offer
        spans = [ok(first, 3), ok(r500(first * 1.6), 4), ok(r500(first * 2.4), 6)][:R.choice([2, 3, 3])]
        last = spans[-1][0]; ask = last * R.uniform(1.3, 1.9); income = ask / (ten * R.uniform(.10, .17))
        cap, acc = ask * R.uniform(1.05, 1.6), R.uniform(.78, 1.0)
    elif kind == 'getting later':              # early loans fine, the latest one slipped
        spans = [ok(first, 3), ok(r500(first * 1.5), 4), ok(r500(first * 2.2), 6, R.randint(16, 45))]
        last = spans[-1][0]; ask = last * R.uniform(1.4, 2.2); income = ask / (ten * R.uniform(.15, .3))
        cap, acc = last * R.uniform(.2, .75), R.uniform(.4, .65)
    elif kind == 'recovered':                  # late once long ago, spotless since
        spans = [ok(first, 3, R.randint(12, 28)), ok(first, 3), ok(r500(first * 1.5), 6), ok(r500(first * 2), 6)]
        last = spans[-1][0]; ask = last * R.uniform(1.3, 2.0); income = ask / (ten * R.uniform(.1, .18))
        cap, acc = last * R.uniform(1.7, 2.6), R.uniform(.55, .8)
    elif kind == 'already repaying':           # a second loan on top of an open one
        spans = [ok(first, 3), ok(r500(first * 1.5), 4)]
        act = (r500(first * R.uniform(1.5, 2.5)), 6, R.choice([0, 0, 4, 9])); ask = first * R.uniform(2, 3.5)
        income = ask / (ten * R.uniform(.2, .35)); cap, acc = 0 if R.random() < .75 else first * R.uniform(.3, .8), R.uniform(.4, .6)
    elif kind == 'old write-off':              # one unpaid loan, one small repaid loan after it
        spans = [(r500(first * 1.8), 6, R.randint(95, 170), 'written_off'), ok(first, 3)]
        ask = first * R.uniform(1.8, 3); income = ask / (ten * R.uniform(.15, .3)); cap, acc = first * R.choice([0, 0, .3]), R.uniform(.35, .6)
    elif kind == 'last loan was small':        # repaid large loans, then took one small one
        big = r500(first * 2.6); spans = [ok(r500(first * 1.5), 4), ok(big, 6), ok(r500(first * .7), 2)]
        ask = big * R.uniform(1.0, 1.3); income = ask / (ten * R.uniform(.1, .17)); cap, acc = big * R.uniform(1.35, 1.9), R.uniform(.6, .9)
    else:                                      # 'asks for little'
        spans = [ok(first, 3), ok(r500(first * 1.4), 6)]; last = spans[-1][0]; ask = last * R.uniform(.6, 1.05)
        income = ask / (ten * R.uniform(.06, .12)); cap, acc = last * R.uniform(1.6, 2.4), R.uniform(.8, 1.0)
    income = r500(min(90000, max(7000, income)))
    ask = r500(ask)
    h = history(spans, act)
    age = (dt.date(2026, 12, 1) - dt.date.fromisoformat(h[0]['disbursed_on'])).days // 30
    return dict(profile=dict(age_band=R.choice(AGES), city_tier=R.choices([1, 2, 3, 4], [30, 26, 26, 18])[0],
                             months_on_app=age + R.randint(0, 4), declared_income=income),
                history=h, request=dict(amount=ask, tenure_months=ten),
                truth=dict(repays_up_to=int(cap // 100 * 100), accepts_from=int(min(ask, max(500, acc * ask // 100 * 100)))))


COUNTS = {'clean but stretched': 24, 'proven and picky': 20, 'getting later': 14, 'recovered': 10,
          'already repaying': 10, 'old write-off': 5, 'last loan was small': 9, 'asks for little': 8}

if __name__ == '__main__':
    kinds = [k for k, n in COUNTS.items() for _ in range(n)]
    R.shuffle(kinds)
    here = Path(__file__).resolve().parent
    with open(here / 'borrowers.jsonl', 'w', encoding='utf-8') as f:
        for i, k in enumerate(kinds, 1):
            f.write(json.dumps(dict(case_id='SL-%03d' % i, **case(k))) + '\n')
    (here / 'families.json').write_text(json.dumps({'SL-%03d' % i: k for i, k in enumerate(kinds, 1)}, indent=0))
