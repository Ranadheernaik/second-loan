# How we built our test cases

`make_cases.py` writes 100 invented returning borrowers with a fixed seed. Each follows one of eight stories. The hidden truth follows from the story, with some spread, and not from our own policy, which gets some of them wrong.

| Story | Cases | What it tests |
| --- | --- | --- |
| Clean but stretched | 24 | Spotless record, but the income and short tenure cannot carry double the last loan |
| Proven and picky | 20 | Two or three good loans and enough income; leaves if the offer is timid |
| Getting later | 14 | Early loans fine, the latest one 16 to 45 days late |
| Recovered | 10 | Late once on the first loan, spotless on three since |
| Already repaying | 10 | Wants a second loan on top of an open one |
| Last loan was small | 9 | Repaid large loans, then a small one, so "twice the last loan" is far too low |
| Asks for little | 8 | Could repay more than the request, and wants nearly all of it |
| Old write-off | 5 | One loan never repaid, one small loan repaid after it |

**Why they are hard.** A policy must read income against the instalment, the order of late payments, open loans and the largest loan repaid. Rules that use only the last loan fail several stories, and declining everyone earns nothing.

**Why they are realistic.** Every signal that decides the truth is visible in the borrower's own record. Incomes were chosen to fit each story, so the mix is a stress test and not a sample of the market.
