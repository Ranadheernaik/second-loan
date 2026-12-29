#!/usr/bin/env python3
"""PS-03 The Second Loan.  python run.py --input borrowers.jsonl --output offers.csv

Standard library only, no network, no randomness: the same input always gives the same output.
"""
import argparse
import csv
import json
import sys

from second_loan.explain import explain, main_reason, what_if
from second_loan.policy import LOSS, choose_amount, choose_tenure
from second_loan.risk import default_chance, facts

UNREADABLE = ('We could not read all your details, so we cannot make an offer right now. '
              'Please check your income and loan details in the app and apply again.',
              'हम आपकी पूरी जानकारी नहीं पढ़ सके, इसलिए अभी कोई ऑफ़र नहीं दे सकते। '
              'कृपया ऐप में अपनी आय और लोन की जानकारी जाँचें और फिर से आवेदन करें।')


def decide_full(b):
    """The decision, plus the working a loan officer may want to see."""
    f = facts(b)
    c = choose_amount(f)
    amount = int(c['amount']) if c['amount'] == int(c['amount']) else c['amount']
    tenure = choose_tenure(f, amount)
    changes = what_if(f) if amount < f['ask'] else []
    en, hi = explain(f, amount, tenure, changes)
    reason = main_reason(f, amount, changes) if changes else 'full_request'
    details = dict(case_id=b['case_id'], requested=f['ask'], offer=amount, tenure_months=tenure,
                   instalment_before_interest=round(amount / tenure) if amount else 0, main_reason=reason,
                   default_chance_like_last_loan=round(default_chance(f, f['last']), 4),
                   chance_not_repaid=round(c['fail'], 4), expected_loss_share=round(LOSS * c['fail'], 4) if amount else 0.0,
                   chance_accepted=round(c['take'], 4), offer_if_changed=dict(changes),
                   # Declined only for lateness: the policy has no automatic way back, so a person should look.
                   needs_a_person=amount == 0 and reason in ('late', 'no_income'))
    return (amount, tenure, en, hi), details


def decide(b):
    return decide_full(b)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--details', help='optional: also write the working behind each decision, one JSON object per line')
    a = ap.parse_args()
    with open(a.input, encoding='utf-8') as f:
        cases = [json.loads(line) for line in f if line.strip()]
    details = []
    with open(a.output, 'w', newline='', encoding='utf-8') as out:
        w = csv.writer(out)
        w.writerow(['case_id', 'offer_amount', 'offer_tenure_months', 'reason_en', 'reason_hi'])
        for b in cases:
            try:
                row, d = decide_full(b)
            except (AttributeError, KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError) as e:
                # A record we cannot read must not stop everyone else's decision. It gets no automatic offer.
                print('case %s: %r' % (b.get('case_id'), e), file=sys.stderr)
                row, d = (0, 0) + UNREADABLE, dict(case_id=b.get('case_id'), offer=0, main_reason='unreadable', needs_a_person=True)
            w.writerow([b['case_id'], *row])
            details.append(d)
    if a.details:
        with open(a.details, 'w', encoding='utf-8') as out:
            out.writelines(json.dumps(d, ensure_ascii=False) + '\n' for d in details)


if __name__ == '__main__':
    main()
