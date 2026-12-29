"""Build the returning-borrower table from the public Prosper export.

Every feature is known on the day the new loan is requested. Only features that also exist in the
hackathon's borrowers.jsonl are used, so the model can be applied there without imputing anything.
"""
import numpy as np
import pandas as pd

SNAPSHOT = pd.Timestamp('2014-03-11')   # date of the public export
FEATURES = ['any_late', 'late_30plus', 'log_stepup', 'log_instalment_to_income', 'has_open_loan',
            'log_n_prior', 'log_relative_income', 'log_instalments_paid']
US_MEDIAN_INCOME = 4700   # dollars a month, among these borrowers


def load(path):
    d = pd.read_csv(path, parse_dates=['LoanOriginationDate', 'ClosedDate'], low_memory=False)
    d = d.drop_duplicates('LoanKey').sort_values(['MemberKey', 'LoanOriginationDate', 'LoanNumber'])
    g = d.groupby('MemberKey')
    d['last_amount'] = g['LoanOriginalAmount'].shift(1)
    r = d[(d.TotalProsperLoans >= 1) & d.last_amount.notna()].copy()
    out = pd.DataFrame(index=r.index)
    out['orig'] = r.LoanOriginationDate
    out['amount'] = r.LoanOriginalAmount
    out['last_amount'] = r.last_amount
    out['term'] = r.Term
    out['income'] = r.StatedMonthlyIncome
    lt, ge = r.ProsperPaymentsLessThanOneMonthLate.fillna(0), r.ProsperPaymentsOneMonthPlusLate.fillna(0)
    out['any_late'] = ((lt + ge) > 0).astype(float)
    out['late_30plus'] = (ge > 0).astype(float)
    out['log_stepup'] = np.log(r.LoanOriginalAmount / r.last_amount).clip(-1.5, 1.5)
    inst = r.LoanOriginalAmount / r.Term
    out['log_instalment_to_income'] = np.log((inst / r.StatedMonthlyIncome.clip(lower=200)).clip(0.005, 0.10))
    out['has_open_loan'] = (r.ProsperPrincipalOutstanding.fillna(0) > 0).astype(float)
    out['log_n_prior'] = np.log(r.TotalProsperLoans.clip(1, 5))
    out['log_relative_income'] = np.log((r.StatedMonthlyIncome / US_MEDIAN_INCOME).clip(0.2, 4))
    # Number of instalments that have fallen due on earlier loans: how long a repayment record we can see.
    out['log_instalments_paid'] = np.log(r.TotalProsperPaymentsBilled.fillna(1).clip(3, 60))
    # Months since the first loan is left out on purpose: here it mostly says how much of a 36-month loan has run,
    # which means nothing for a borrower who has fully repaid a 3-month loan.
    # TARGET: the new loan first defaults within 12 months of being paid out.
    out['y'] = (r.LoanFirstDefaultedCycleNumber.le(12) & r.LoanStatus.isin(['Chargedoff', 'Defaulted'])).astype(int)
    # Only loans with a complete 12-month window have a knowable target.
    out['mature'] = r.LoanOriginationDate + pd.DateOffset(months=12) <= SNAPSHOT
    return out[out.mature].drop(columns='mature')
