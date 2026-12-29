"""Fairness check. Usage: python fairness/check.py

Gender and region are generated here, separately, and are never written into the borrowers file.
"""
import json, math, random, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from run import decide
from second_loan.policy import choose_amount
from second_loan.risk import default_chance, facts
from simulator.world import AGES, WORLDS, people, truth

REGIONS = ['North', 'South', 'East', 'West']


class Watch(dict):
    """A dict that records which fields are read."""
    seen = set()

    def __getitem__(self, k):
        Watch.seen.add(k); return super().__getitem__(k)

    def get(self, k, d=None):
        Watch.seen.add(k); return super().get(k, d)


def fields_read(bs):
    Watch.seen = set()
    for b in bs:
        decide(Watch({**b, 'profile': Watch(b['profile']), 'request': Watch(b['request']), 'history': [Watch(l) for l in b['history']]}))
    return sorted(Watch.seen)


def ols(y, X):
    """Coefficients and robust standard errors."""
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    inv = np.linalg.pinv(X.T @ X)
    return b, np.sqrt(np.diag(inv @ (X.T * e**2) @ X @ inv))


def main(n=4000):
    r = random.Random(42)
    bs = people(n, 777)
    # Unequal starting points on purpose: women and the East report lower incomes, so raw offers will differ.
    gender = ['woman' if r.random() < 0.2 else 'man' for _ in bs]        # near the CRIF share of fintech borrowers
    region = [r.choice(REGIONS) for _ in bs]
    for b, g, z in zip(bs, gender, region):
        cut = (0.85 if g == 'woman' else 1) * (0.88 if z == 'East' else 1)
        b['profile']['declared_income'] = int(b['profile']['declared_income'] * cut // 500 * 500)
    fs = [facts(b) for b in bs]
    offers = np.array([choose_amount(f)['amount'] for f in fs])
    ask = np.array([f['ask'] for f in fs])
    share = offers / ask

    used = fields_read(bs[:300])
    flips = 0
    for b in bs[:500]:
        base = decide(b)
        for age in sorted(set(AGES)):
            for tier in (1, 2, 3, 4):
                flips += decide({**b, 'profile': {**b['profile'], 'age_band': age, 'city_tier': tier}}) != base

    pd_ = np.array([default_chance(f, f['last']) for f in fs])
    base_cols = [np.ones(n), np.log(pd_), np.log(pd_)**2]
    more = [np.log([f['income'] for f in fs]), np.log(ask / [f['proven'] for f in fs]), np.log([f['proven'] for f in fs]),
            np.array([f['tenure'] for f in fs], float), np.array([min(f['late'], 60) for f in fs], float),
            np.array([f['active'] for f in fs], float), np.array([f['written_off'] for f in fs], float)]
    groups = [np.array([g == 'woman' for g in gender], float)] + [np.array([z == k for z in region], float) for k in REGIONS[1:]]
    names = ['women compared with men'] + ['%s compared with North' % k for k in REGIONS[1:]]
    out = dict(n=n, fields_read=used, prohibited_or_group_fields_read=[k for k in used if k in ('age_band', 'city_tier', 'gender', 'region')],
               decisions_changed_when_age_and_city_tier_are_swapped=int(flips), comparisons=500 * 20, gaps={})
    for label, cols in (('raw', [np.ones(n)]), ('same_risk', base_cols), ('same_risk_and_need', base_cols + more)):
        X = np.column_stack(cols + groups)
        b, se = ols(share, X)
        k = X.shape[1] - len(groups)
        out['gaps'][label] = {nm: dict(points=100 * float(b[k + i]), low=100 * float(b[k + i] - 1.96 * se[k + i]),
                                       high=100 * float(b[k + i] + 1.96 * se[k + i])) for i, nm in enumerate(names)}
    # Same true capacity, same treatment? Uses the simulator's hidden truth.
    rr = random.Random(9)
    ts = [truth(f, WORLDS['Base case'], rr) for f in fs]
    good = np.array([t['repays_up_to'] >= f['ask'] for t, f in zip(ts, fs)])
    out['share_of_request_offered_when_they_could_repay_it_all'] = {
        **{g: float(share[good & (np.array(gender) == g)].mean()) for g in ('woman', 'man')},
        **{z: float(share[good & (np.array(region) == z)].mean()) for z in REGIONS}}
    (ROOT / 'report/fairness.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
