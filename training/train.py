"""Train the returning-borrower risk model with an out-of-time test. Usage: python training/train.py prosperLoanData.csv"""
import json, sys
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from features import FEATURES, load
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
# RBI Financial Stability Report, June 2026: defaults on fintech personal loans up to Rs 50,000, March 2026.
INDIA_RATE = 0.064


def logit(p): return np.log(p / (1 - p))


def main(path):
    o = load(path)
    # A 12-month gap: every training outcome was already known on the first test day.
    train = o[(o.orig >= '2009-07-01') & (o.orig < '2011-07-01')]
    test = o[o.orig >= '2012-07-01']
    m = LogisticRegression(C=1.0, max_iter=1000).fit(train[FEATURES], train.y)
    p = m.predict_proba(test[FEATURES])[:, 1]
    gbm = HistGradientBoostingClassifier(max_depth=3, learning_rate=.05, max_iter=150, min_samples_leaf=100,
                                         random_state=0).fit(train[FEATURES], train.y)
    pg = gbm.predict_proba(test[FEATURES])[:, 1]
    recal = LogisticRegression(C=1e6).fit(logit(p).reshape(-1, 1), test.y)
    rng = np.random.default_rng(0)
    boot = []
    y = test.y.to_numpy()
    for _ in range(500):
        i = rng.integers(0, len(y), len(y))
        boot.append(roc_auc_score(y[i], p[i]))
    q = np.quantile(p, np.linspace(0, 1, 6)); b = np.clip(np.searchsorted(q, p, side='right') - 1, 0, 4)
    bins = [dict(n=int((b == k).sum()), predicted=float(p[b == k].mean()), actual=float(y[b == k].mean())) for k in range(5)]
    by = {}
    for col in ('any_late', 'has_open_loan'):
        by[col] = {str(int(v)): dict(n=int(len(s)), rate=float(s.y.mean())) for v, s in o[o.orig >= '2009-07-01'].groupby(col)}
    s = o[o.orig >= '2009-07-01']
    by['stepup'] = {n: dict(n=int(len(t)), rate=float(t.y.mean())) for n, t in
                    (('smaller', s[s.log_stepup < -.2]), ('similar', s[s.log_stepup.between(-.2, .2)]), ('larger', s[s.log_stepup > .2]))}
    metrics = dict(train_n=len(train), train_defaults=int(train.y.sum()), test_n=len(test), test_defaults=int(y.sum()),
                   auc=float(roc_auc_score(y, p)), auc_ci=[float(v) for v in np.quantile(boot, [.025, .975])],
                   auc_gbm=float(roc_auc_score(y, pg)), brier=float(brier_score_loss(y, p)),
                   brier_constant=float(brier_score_loss(y, np.full(len(y), train.y.mean()))),
                   mean_predicted=float(p.mean()), mean_actual=float(y.mean()),
                   calibration_slope=float(recal.coef_[0][0]), bins=bins, raw_rates=by)
    model = dict(target='first default within 12 months of disbursal', features=FEATURES,
                 intercept=float(m.intercept_[0]), coef=[float(c) for c in m.coef_[0]],
                 india_shift=0.0, metrics=metrics)
    (ROOT / 'models/risk_model.json').write_text(json.dumps(model, indent=1))
    # Level only: move the average for loans a cautious lender would approve to the published Indian rate.
    from second_loan import risk
    from simulator.world import people, cautious_lender
    risk.MODEL = model
    pool = [(f, cautious_lender(f)) for f in map(risk.facts, people(4000, seed=11))]
    pool = [(f, a) for f, a in pool if a > 0]
    lo, hi = -3.0, 3.0
    for _ in range(40):
        model['india_shift'] = (lo + hi) / 2
        rate = sum(risk.default_chance(f, a) for f, a in pool) / len(pool)
        lo, hi = (model['india_shift'], hi) if rate < INDIA_RATE else (lo, model['india_shift'])
    (ROOT / 'models/risk_model.json').write_text(json.dumps(model, indent=1))
    fig, ax = plt.subplots(figsize=(4.6, 3.6))
    ax.plot([0, .14], [0, .14], color='#999', lw=1, ls='--')
    x = [100*k['predicted'] for k in bins]; yy = [100*k['actual'] for k in bins]
    err = [196*np.sqrt(k['actual']*(1-k['actual'])/k['n']) for k in bins]
    ax.clear(); ax.plot([0, 14], [0, 14], color='#999', lw=1, ls='--', label='perfect')
    ax.errorbar(x, yy, yerr=err, fmt='o', color='#0b6e4f', capsize=3, label='five risk groups, 95% interval')
    ax.set(xlabel='Predicted default within 12 months (%)', ylabel='Actual (%)', xlim=(0, 14), ylim=(0, 14))
    ax.legend(frameon=False); ax.spines[['top', 'right']].set_visible(False)
    fig.tight_layout(); fig.savefig(ROOT / 'report/calibration.png', dpi=170)
    print(json.dumps(model, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
