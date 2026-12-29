"""Chance that a returning borrower defaults on a new loan. Standard library only."""
import json
import math
from pathlib import Path

MODEL = json.loads((Path(__file__).resolve().parent.parent / 'models/risk_model.json').read_text())


MEDIAN_INCOME = 22000   # rupees a month, the middle of our synthetic borrowers


def clip(v, lo, hi):
    return max(lo, min(hi, v))


def facts(b):
    """The only things about a borrower that the policy is allowed to see.

    age_band and city_tier are deliberately not read: see the fairness check.
    """
    hist = sorted(b['history'], key=lambda l: str(l.get('disbursed_on') or ''))
    closed = [l for l in hist if l['status'] == 'closed'] or hist[:1]
    active = [l for l in hist if l['status'] == 'active']
    last = closed[-1]
    late_all = max(int(l.get('max_days_late') or 0) for l in hist)
    # A late payment counts half as much for every on-time loan repaid after it. This is our judgment, not a finding.
    since, streak, unbroken, late = 0, 0, True, max([int(l.get('max_days_late') or 0) for l in active] or [0])
    for l in reversed(closed):
        d = int(l.get('max_days_late') or 0)
        late = max(late, d * 0.5 ** since)
        unbroken = unbroken and d <= 2
        since += d <= 2                      # on-time loans repaid after the one we look at next
        streak += unbroken                   # on-time loans in a row up to today
    good = [l['amount'] for l in closed if int(l.get('max_days_late') or 0) < 30]
    return dict(ask=float(b['request']['amount']), tenure=int(b['request']['tenure_months']),
                income=float(b['profile'].get('declared_income') or 0),
                last=float(last['amount']), proven=float(max(good) if good else 0.5 * last['amount']),
                late=late, late_all=late_all,
                n_clean=streak, n_closed=len(closed), active=bool(active),
                owed=float(sum(l['amount'] for l in active)),
                paid=sum(int(l['tenure_months']) for l in closed),
                written_off=any(l['status'] == 'written_off' for l in hist))


def default_chance(f, amount):
    """12-month default chance for a loan of this size, on the India-level scale."""
    inst = amount / max(1, f['tenure'])
    x = dict(any_late=clip((f['late'] - 2) / 13, 0, 1), late_30plus=float(f['late'] >= 30),
             log_stepup=clip(math.log(amount / f['last']), -1.5, 1.5),
             # Kept inside the range the training data covers.
             log_instalment_to_income=math.log(clip(inst / f['income'] if f['income'] > 0 else 0.10, 0.005, 0.10)),
             has_open_loan=float(f['active']), log_n_prior=math.log(clip(f['n_closed'], 1, 5)),
             log_relative_income=math.log(clip(f['income'] / MEDIAN_INCOME, 0.2, 4)),
             log_instalments_paid=math.log(clip(f['paid'], 3, 60)))
    z = MODEL['intercept'] + MODEL['india_shift'] + sum(c * x[k] for k, c in zip(MODEL['features'], MODEL['coef']))
    return 1 / (1 + math.exp(-z))
