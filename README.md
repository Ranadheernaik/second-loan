# Apex · PS-03 The Second Loan

Team ID: TB-147

## How to run

```bash
pip install -r requirements.txt          # installs nothing: standard library only
python run.py --input borrowers.jsonl --output offers.csv
python run.py --input borrowers.jsonl --output offers.csv --details details.jsonl   # optional: working behind each decision
python -m unittest discover tests        # optional checks
python demo/app.py                       # optional live demo at http://localhost:8000
```

Speed: 3,000 borrowers take about 1.5 seconds, explanations included.

## What we built

1. **Risk model** (`training/`, `models/risk_model.json`). Target: the new loan first defaults within 12 months. Trained on July 2009 to June 2011, tested on loans from July 2012 on.
2. **Policy** (`second_loan/policy.py`). For each possible amount it works out the chance the borrower accepts and the chance they repay, averaged over 96 beliefs about repayment capacity, and picks the amount with the best expected value. It leans towards the gloomiest beliefs when the borrower's record is short. Expected loss is held under 4% on every offer, as the policy estimates it. It never offers more than was asked.
3. **Simulator** (`simulator/`). Six worlds, five policies including one that learns from outcomes, a stress test in 120 random markets, and a demonstration of selection bias. Limits are in `report/memo.pdf`.
4. **Explanations** (`second_loan/explain.py`). Three sentences in each language. The reason comes from rerunning the policy with one fact changed at a time, and the demo shows those results.
5. **Fairness check** (`fairness/check.py`). Gender and region are generated separately and never reach the policy.

## Rebuild the results

```bash
pip install -r training/requirements.txt
python training/train.py prosperLoanData.csv
python training/world_weights.py
python simulator/compare.py
python simulator/stress.py
python fairness/check.py
python testcases/make_cases.py
```

## Data, models and tools used

| What | Where | Licence |
| --- | --- | --- |
| Prosper loan export, 2005 to 2014 (training only, not in this repository) | https://s3.amazonaws.com/udacity-hosted-downloads/ud651/prosperLoanData.csv | Published by Prosper and hosted by Udacity; we found no explicit licence |
| Default rate of 6.4% on fintech loans up to Rs 50,000 | RBI Financial Stability Report, June 2026, as reported at https://www.loansjagat.com/news/fintech-small-ticket-personal-loan-defaults-rose-to-6-4-percent-by-march-2026-rbi-fsr-warns | Public figure |
| Age mix and average exposure | CRIF High Mark FinSight Digital, August 2026: https://www.crifscore.com/media/7348/finsight-digital-report-august-2026.pdf | Public figures |
| RBI Digital Lending Directions 2025 | https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12848 | Public |
| RBI Responsible Business Conduct Directions 2025 | https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12942 | Public |
| scikit-learn, pandas, numpy, matplotlib (training and charts only) | PyPI | BSD-style |
| Claude (Anthropic), AI assistant | Used to write code, documents and Hindi text | Commercial service |

No pretrained model is used. No personal or customer data is used, and every borrower in the demo and test cases is invented.
