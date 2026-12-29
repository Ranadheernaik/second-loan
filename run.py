#!/usr/bin/env python3
"""PS-03 The Second Loan.  python run.py --input borrowers.jsonl --output offers.csv

Standard library only, no network, no randomness: the same input always gives the same output.
"""
import argparse
import csv
import json
import sys

from second_loan.explain import explain
from second_loan.policy import choose_amount, choose_tenure
from second_loan.risk import facts


def decide(b):
    f = facts(b)
    amount = choose_amount(f)['amount']
    amount = int(amount) if amount == int(amount) else amount
    tenure = choose_tenure(f, amount)
    return (amount, tenure) + explain(f, amount, tenure)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    a = ap.parse_args()
    with open(a.input, encoding='utf-8') as f, open(a.output, 'w', newline='', encoding='utf-8') as out:
        w = csv.writer(out)
        w.writerow(['case_id', 'offer_amount', 'offer_tenure_months', 'reason_en', 'reason_hi'])
        for line in f:
            if not line.strip():
                continue
            b = json.loads(line)
            try:
                row = decide(b)
            except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError) as e:
                # A record we cannot read must not stop everyone else's decision. It gets no automatic offer.
                print('case %s: %r' % (b.get('case_id'), e), file=sys.stderr)
                row = (0, 0, 'We could not read all your details, so we cannot make an offer right now. '
                             'Please check your income and loan details in the app and apply again.',
                       'हम आपकी पूरी जानकारी नहीं पढ़ सके, इसलिए अभी कोई ऑफ़र नहीं दे सकते। '
                       'कृपया ऐप में अपनी आय और लोन की जानकारी जाँचें और फिर से आवेदन करें।')
            w.writerow([b['case_id'], *row])


if __name__ == '__main__':
    main()
