"""python -m unittest discover tests"""
import re, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from run import decide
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

    def test_odd_inputs(self):
        b = PEOPLE[0]
        for inc, ask in ((0, 5000), (1e9, 7), (20000, 12345.5), (20000, 5e7)):
            r = decide({**b, 'profile': {**b['profile'], 'declared_income': inc}, 'request': dict(amount=ask, tenure_months=1)})
            self.assertLessEqual(r[0], ask)


if __name__ == '__main__':
    unittest.main()
