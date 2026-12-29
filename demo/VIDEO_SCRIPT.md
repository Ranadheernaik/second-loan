# Demo video script (about 4 minutes)

Before recording: run `python demo/app.py`, open http://localhost:8000, and open `report/deck.pdf` full screen.

| Time | Show | Say |
| --- | --- | --- |
| 0:00 | Deck, slide 1 | "Someone borrows 5,000 rupees and pays it back. Now they ask for 15,000. Lend too little and you hold them back. Lend too much and you push them into debt. This is how we decide." |
| 0:20 | Slide 2 | "The usual rule is to double the last loan. In our simulation, that leaves 29 in 100 borrowers in default. Our policy brings that to about 1 in 100, and still makes an offer to 79 in 100." |
| 0:45 | Demo, Asha | "Asha is invented, like everyone here. She has one clean loan of 5,000 and asks for 15,000. We offer 6,500, and tell her why in English and Hindi." Read the Hindi aloud. Then scroll down: "The chart shows how the risk grows with the amount, and the table shows what would change the offer." |
| 1:20 | Demo, Ravi | "Ravi has repaid three loans on time and earns enough. He gets a much larger offer." |
| 1:40 | Demo, Meena, then Imran | "Meena was 18 days late, so we do not lend now. We say what she can do, and flag her case for a person to review. Imran is still repaying a loan, so we ask him to finish it first." |
| 2:10 | Terminal: `python run.py --input testcases/borrowers.jsonl --output offers.csv` | "The same policy runs on our 100 test cases in under a second, with no internet." |
| 2:25 | Slide 3 | "The risk model learned from public loans to returning borrowers and was tested on loans from a year later. When it says 9 percent, about 10 percent default." |
| 2:50 | Slide 4 | "There is a trap here. We only see repayment on loans someone approved, so big loans look safer than they are. We do not trust the data on this point. We keep 96 different beliefs, matched to India's published default rate. That handles the bias but does not remove it." |
| 3:20 | Slide 5 | "We beat the ladder in all six simulated worlds, and in 120 more drawn at random. To be honest about it: declining everyone also scores well, and in the two harshest worlds it beats us. But it helps nobody." |
| 3:45 | Slide 7 | "Changing age or city changed none of 10,000 decisions, and men and women with the same risk got nearly the same offers." |
| 4:00 | Slide 8 | "With a real lender, we would test offer sizes in a small trial and let the policy learn from the results. Thank you." |
