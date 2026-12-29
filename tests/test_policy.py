"""python -m unittest discover tests"""
import re, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from run import decide, decide_full
from second_loan.policy import EL_CAP, LOSS, choose_amount
from second_loan.risk import facts
from simulator.world import people

PEOPLE = people(400, 2026)
BANNED = re.compile(r'guarantee|will get|promise|must|legal|police|penalt|blacklist|गारंटी|वादा|कानूनी|पुलिस|ज़रूर मिलेगा', re.I)


class T(unittest.TestCase):
    def test_every_decision(self):
        for b in PEOPLE:
            amount, tenure, en, hi = decide(b)
            f = facts(b)
            self.assertLessEqual(amount, f['ask'])
            self.assertTrue((amount == 0 and tenure == 0) or tenure >= 1)
            self.assertEqual(len(re.findall(r'[.](?:\s|$)', en)), 3, en)
            self.assertEqual(hi.count('।'), 3, hi)
            self.assertIsNone(BANNED.search(en + hi), en + hi)
            if amount:
                self.assertLessEqual(LOSS * choose_amount(f)['fail'], EL_CAP)

    def test_more_late_days_never_raise_the_offer(self):
        for b in PEOPLE[:100]:
            f = facts(b)
            self.assertLessEqual(choose_amount({**f, 'late': f['late'] + 20})['amount'], choose_amount(f)['amount'])

    def test_more_income_never_lowers_the_offer(self):
        for b in PEOPLE[:100]:
            f = facts(b)
            self.assertGreaterEqual(choose_amount({**f, 'income': 1.5 * f['income']})['amount'], choose_amount(f)['amount'])

    def test_old_lateness_fades_but_is_not_forgotten(self):
        loan = lambda i, late: dict(amount=8000, tenure_months=4, disbursed_on='202%d-01-01' % i, closed_on='202%d-06-01' % i,
                                    max_days_late=late, status='closed')
        late = lambda *days: facts({**PEOPLE[0], 'history': [loan(i, d) for i, d in enumerate(days)]})['late']
        self.assertEqual(late(20), 20)
        self.assertEqual(late(20, 0, 0), 5)
        self.assertEqual(late(60, 5), 60)     # a slightly late loan does not wipe out a very late one

    def test_the_named_reason_really_holds_the_offer_back(self):
        for b in PEOPLE:
            (amount, *_), d = decide_full(b)
            if d['offer_if_changed'] and max(d['offer_if_changed'].values()) > amount:
                self.assertEqual(d['offer_if_changed'][d['main_reason']], max(d['offer_if_changed'].values()))

    def test_odd_inputs(self):
        b = PEOPLE[0]
        for inc, ask in ((0, 5000), (1e9, 7), (20000, 12345.5), (20000, 5e7)):
            r = decide({**b, 'profile': {**b['profile'], 'declared_income': inc}, 'request': dict(amount=ask, tenure_months=1)})
            self.assertLessEqual(r[0], ask)


if __name__ == '__main__':
    unittest.main()
