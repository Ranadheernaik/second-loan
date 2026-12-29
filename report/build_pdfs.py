"""Rebuild memo.pdf and deck.pdf from the result files. Needs matplotlib and Google Chrome.
Usage: python report/build_pdfs.py <folder with Noto Sans Devanagari woff2 files>"""
import base64, json, subprocess, sys, tempfile
from pathlib import Path
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
H = Path(__file__).resolve().parent
sys.path.insert(0, str(H.parent))
from run import decide
b64 = lambda p: base64.b64encode(Path(p).read_bytes()).decode()
S = json.loads((H / 'simulation.json').read_text()); FA = json.loads((H / 'fairness.json').read_text())
ST = json.loads((H / 'stress.json').read_text())
M = json.loads((H.parent / 'models/risk_model.json').read_text())['metrics']
G, GREY, RED = '#0b6e4f', '#9aa5a0', '#b5452c'
plt.rcParams.update({'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})

fig, ax = plt.subplots(figsize=(8.6, 3.7))
W = list(S['policies']); P = [('Value-based (shipped)', '#257de0'), ('Value-based, learning', '#f47230'), ('Risk-based grades', '#00b894')]
for i, (k, c) in enumerate(P):
    ax.bar([x + (i - 1) * .26 for x in range(len(W))], [S['policies'][w][k]['score'] for w in W], .25, color=c, label=k)
for x, w in enumerate(W):
    v = S['policies'][w]['Decline everyone']['score']
    ax.plot([x - .42, x + .42], [v, v], color='#1c2b26', lw=2, label='Decline everyone' if x == 0 else None)
ax.set_xticks(range(len(W)), [w.replace(' ', '\n', 1) for w in W]); ax.set_ylabel('Score (ladder = 0)'); ax.set_ylim(0, 105)
ax.legend(frameon=False, ncol=4, loc='upper center', bbox_to_anchor=(.5, 1.17), fontsize=9); fig.tight_layout()
fig.savefig(H / 'policies.png', dpi=170)

fig, ax = plt.subplots(figsize=(5, 3.4)); B = S['selection_bias']; X = [float(k) for k in B]
ax.plot(X, [100 * v['true_for_everyone'] for v in B.values()], 'o-', color=RED); ax.plot(X, [100 * v['in_the_books'] for v in B.values()], 'o-', color=G)
ax.text(1.95, 42, 'truth, all borrowers', color='#1c2b26', ha='right'); ax.text(2.5, 2, "what the lender's books show", color='#1c2b26', ha='right')
ax.set(xlabel='New loan as a multiple of the last one', ylabel='Default rate (%)', ylim=(0, 55), xticks=X); fig.tight_layout()
fig.savefig(H / 'selection_bias.png', dpi=170)

fonts = ''.join("@font-face{font-family:D;font-weight:%s;src:url(data:font/woff2;base64,%s)}" % (w, b64(Path(sys.argv[1]) / ('noto-sans-devanagari-devanagari-%s-normal.woff2' % w))) for w in (400, 700))
img = lambda n: 'data:image/png;base64,' + b64(H / n)
base, stress = S['policies']['Base case'], S['policies']['Tight budgets']
v, lad, rb, ln = base['Value-based (shipped)'], base['Fixed ladder'], base['Risk-based grades'], base['Value-based, learning']
gap = FA['gaps']['same_risk_and_need']; pc = lambda x, d=1: '%.*f%%' % (d, 100 * x)
NC, SH = 'No extra caution', 'Caution eases with record (shipped)'
bs = list(ST['bands'].values()); cost = bs[0]['scores'][NC] - bs[0]['scores'][SH]; gain = bs[2]['scores'][SH] - bs[2]['scores'][NC]
def srow(n, k): return '<tr><td>%s</td>' % n + ''.join('<td>%.1f</td>' % v['scores'][k] for v in bs) + '</tr>'
def row(n, k): return '<tr><td>%s</td>' % n + ''.join('<td>%.0f</td>' % S['policies'][w][k]['score'] for w in W) + '</tr>'
gaprows = ''.join('<tr><td>%s</td><td>%+.1f</td><td>%+.1f to %+.1f</td></tr>' % (k[0].upper() + k[1:], g['points'], g['low'], g['high']) for k, g in gap.items())
bias = B['2.0']
EX = dict(case_id='x', profile=dict(age_band='25-34', city_tier=3, months_on_app=9, declared_income=22000),
          history=[dict(amount=5000, tenure_months=4, disbursed_on='2026-03-01', closed_on='2026-07-01', max_days_late=0, status='closed')],
          request=dict(amount=15000, tenure_months=6))
_, _, en, hi = decide(EX)

memo = f'''<style>@page{{size:A4;margin:17mm 18mm}}body{{font:10.4pt/1.45 Arial,D,sans-serif;color:#1c2b26}}h1{{font-size:19pt;margin:0 0 2pt}}h2{{font-size:12.5pt;color:{G};margin:12pt 0 3pt;break-after:avoid}}p{{margin:0 0 6pt}}
table{{border-collapse:collapse;width:100%;font-size:9.4pt;margin:4pt 0 8pt}}td,th{{border-bottom:1px solid #d5dcd8;padding:3pt 5pt;text-align:left}}figure{{margin:4pt 0;break-inside:avoid;text-align:center}}</style>
<h1>The Second Loan: policy memo</h1><p>Team Apex (TB-147) · PS-03 · Build for Billions · All borrowers are synthetic</p>
<h2>What we recommend</h2>
<p>Replace the "double the last loan" ladder with a policy that weighs what each borrower could gain against what an oversized loan would cost. In our base-case simulation it offers a loan to {pc(v['offered'],0)} of returning borrowers and keeps expected loss at {pc(v['expected_loss'])} of the amount lent, against {pc(lad['expected_loss'])} for the ladder and {pc(rb['expected_loss'])} for simple risk grades.</p>
<h2>Risk model</h2>
<p><b>Target.</b> The new loan first defaults within 12 months of being paid out. Loans without a full 12 months of follow-up are excluded.</p>
<p><b>Data.</b> The public Prosper export (113,000 US loans, 2005 to 2014). It records each repeat borrower's earlier loans and how they were repaid. We wanted Home Credit too, but could not download it from Kaggle where this was built.</p>
<p><b>Time split.</b> Trained on {M['train_n']:,} loans from July 2009 to June 2011, tested on {M['test_n']:,} loans from July 2012 on. The one-year gap means every training outcome was known before the first test loan.</p>
<p><b>Result.</b> AUC is {M['auc']:.2f} (95% interval {M['auc_ci'][0]:.2f} to {M['auc_ci'][1]:.2f}), so ranking is modest. Calibration is good: slope {M['calibration_slope']:.2f}, average predicted {pc(M['mean_predicted'])}, actual {pc(M['mean_actual'])}. A gradient-boosted model did worse ({M['auc_gbm']:.2f}). Of the features, a late payment on an earlier loan and a loan still open raise risk most.</p>
<figure><img src="{img('calibration.png')}" style="height:58mm"><img src="{img('selection_bias.png')}" style="height:58mm"></figure>
<p><b>Moving it to India.</b> We shift the average level so that loans a cautious lender would approve default at 6.4%, the rate the Reserve Bank's June 2026 Financial Stability Report gives for fintech loans up to Rs 50,000. That figure is a snapshot of overdue loans rather than a 12-month rate, so the match is approximate. We could not test the ranking on Indian borrowers.</p>
<h2>The selection-bias problem</h2>
<p>We only see repayment for loans that somebody approved, at the size they approved. In the Prosper data, borrowers who took a <i>larger</i> loan than last time defaulted slightly <i>less</i> ({pc(M['raw_rates']['stepup']['larger']['rate'])}) than those who took a similar one ({pc(M['raw_rates']['stepup']['similar']['rate'])}). Read literally, bigger loans look safe. The likelier reason is that lenders gave bigger loans to people they already trusted.</p>
<p>The right-hand chart shows the size of this effect in our simulator. For loans at twice the last one, the lender's books show {pc(bias['in_the_books'],0)} defaults, while the rate across everyone is {pc(bias['true_for_everyone'],0)}.</p>
<p>So we do not let the model decide how much more a person can carry. The policy holds 96 different beliefs about how capacity grows, weighted so that together they reproduce the 6.4% rate. This does not remove the bias. Only a small, randomised trial of offer sizes could do that.</p>
<h2>Policies compared</h2>
<p>Scores use the published rule: the ladder is 0 and perfect knowledge is 100. Each world has 9,000 simulated borrowers.</p>
<table><tr><th>Policy</th>{''.join('<th>%s</th>' % w for w in W)}</tr>{row('Fixed ladder','Fixed ladder')}{row('Risk-based grades','Risk-based grades')}{row('Value-based (shipped)','Value-based (shipped)')}{row('Value-based, learning','Value-based, learning')}{row('Decline everyone','Decline everyone')}</table>
<p><b>Declining everyone scores well under this rule</b>, because one bad loan costs as much as ten good ones earn. A high score alone therefore does not show that a policy helps people. Ours beats declining everyone in the three worlds closest to the published default rate, matches it in "Lateness means little", and loses to it in the two harshest, where defaults run at nearly six times that rate. The 4% loss limit is applied using our beliefs, so when those are wrong actual losses exceed it: {pc(stress['Value-based (shipped)']['expected_loss'],0)} in "Tight budgets".</p>
<p>The learning version updates its beliefs from each batch of outcomes. It cuts most of the damage in the two harshest worlds and costs less than a point elsewhere. We ship the fixed version because the evaluation gives no feedback to learn from. A real lender should run the learning one.</p>
<h2>Stress test: 120 random markets</h2>
<p>Six hand-picked worlds can flatter a policy, so we also drew 120 markets at random, using 1,200 borrowers in each. Our first version lost too much in the harsh ones. We therefore added caution: the policy now gives extra weight to its gloomiest beliefs, and eases off as a borrower builds up on-time loans.</p>
<table><tr><th>Average score, by the market's default rate</th>{''.join('<th>%s (%d)</th>' % (b, v['n']) for b, v in ST['bands'].items())}</tr>{srow('Without the added caution','No extra caution')}{srow('Shipped, caution eases with record','Caution eases with record (shipped)')}{srow('Same caution for everyone','Same caution for everyone')}{srow('Risk-based grades','Risk-based grades')}{srow('Decline everyone','Decline everyone')}</table>
<p>The shipped policy beats the ladder in all {ST['markets']} markets. The caution costs {cost:.1f} points in low-default markets and gains {gain:.0f} in the harshest. We set its strength by judgment after looking at simulated results like these, so treat the gain as approximate. Applying the same caution to everyone scores slightly higher in harsh markets, but it holds back people with a long clean record, so easing it is a judgment in their favour.</p>
<h2>What the simulator cannot tell you</h2>
<p>Only the default rate and age mix come from public figures. How capacity grows, who walks away from a low offer and how incomes are spread are our assumptions. It has no interest rates, no job losses that hit many people at once, and no borrowing from other apps.</p>
<h2>Fairness</h2>
<p>The policy never reads age band or city tier. Swapping them across {FA['comparisons']:,} comparisons changed {FA['decisions_changed_when_age_and_city_tier_are_swapped']} decisions. We then gave {FA['n']:,} synthetic borrowers a gender and region the policy cannot see, with lower incomes for women and for the East. The table shows the gap in the share of the request offered, among people with the same risk, income and request.</p>
<table><tr><th>Comparison</th><th>Gap (percentage points)</th><th>95% interval</th></tr>{gaprows}</table>
<p>No gap is clearly different from zero. Income is still an input, so a group that earns less will get smaller loans on average. These groups are invented, so this tests the policy's logic and not real-world outcomes.</p>
<h2>Explanations</h2>
<p>To find the reason, we rerun the policy with one fact changed at a time and name the fact that would have raised the offer most. Each message gives the decision, the reason and a next step. Running with <b style="white-space:nowrap">--details</b> also saves the working behind each decision for a loan officer. Example:</p>
<p style="border-left:3px solid {G};padding-left:8pt">{en}<br><br>{hi}</p>
<p><b>Known gap.</b> A borrower on a low income who was about ten or more days late on their only loan is declined at any size, and the policy has no automatic way back for them. The details file flags these cases for a person to review. A late payment does count half as much for every on-time loan repaid after it.</p>
<h2>Rules we worked from</h2>
<p>RBI Digital Lending Directions 2025: a limit is never raised without the borrower's request (para 7), so we never offer more than was asked. RBI Responsible Business Conduct Directions 2025: messages are in a language the borrower understands (para 10). Reasons for a decline or a lower offer follow the hackathon brief. Before launch, a lender would add the Key Fact Statement and cooling-off terms.</p>'''

slides = [
 f'<h1>The Second Loan</h1><p class="big">How much should someone who repaid Rs 5,000 be lent next?</p><p>Team Apex (TB-147) · PS-03 · Build for Billions · All borrowers are synthetic</p>',
 f'<h2>Doubling the last loan overstretches people</h2><div class="two"><div><p class="num">{pc(lad["defaulted"],0)}</p><p>of borrowers end up in default when everyone is offered up to twice their last loan</p></div><div><p class="num g">{pc(v["defaulted"],0)}</p><p>with our policy, which still makes an offer to {pc(v["offered"],0)} of them</p></div></div><p class="f">Base-case simulation, 9,000 borrowers. Fewer people take our offer: {pc(v["accepted"],0)} against {pc(lad["accepted"],0)}.</p>',
 f'<h2>The risk model says what it means</h2><div class="two"><img src="{img("calibration.png")}"><div><p>Trained on 2009 to 2011 loans to returning borrowers, tested on loans from a year later.</p><p>When it says 9%, about 10% default.</p><p>Ranking is modest (AUC {M["auc"]:.2f}), so we do not lean on it alone.</p></div></div><p class="f">Public Prosper data, {M["test_n"]:,} test loans.</p>',
 f'<h2>Past loans make big step-ups look safer than they are</h2><div class="two"><img src="{img("selection_bias.png")}"><div><p>Lenders give bigger loans to people they already trust, and only those loans get recorded.</p><p>So the policy keeps 96 beliefs about how much more people can carry, matched to India\'s published 6.4% default rate.</p></div></div><p class="f">Simulated lender. The bias is handled, not removed.</p>',
 f'<h2>Our policy beats the ladder in every market we tried</h2><img class="w" src="{img("policies.png")}"><p class="f">Also true in all 120 randomly drawn markets. Declining everyone (black line) scores well too, because one bad loan costs ten good ones, and it beats us in the two harshest worlds.</p>',
 f'<h2>Every answer says why, and what to do next</h2><div class="two t"><p>{en}</p><p>{hi}</p></div>',
 f'<h2>Same risk, about the same offer</h2><div class="two"><div><p class="num g">{FA["decisions_changed_when_age_and_city_tier_are_swapped"]}</p><p>of {FA["comparisons"]:,} decisions changed when we swapped age and city tier</p></div><div><p class="num g">{gap["women compared with men"]["points"]:+.1f} pts</p><p>gap in the share of the request offered to women, at the same risk, income and request (95% interval {gap["women compared with men"]["low"]:+.1f} to {gap["women compared with men"]["high"]:+.1f})</p></div></div><p class="f">Synthetic groups. Lower incomes still lead to smaller loans.</p>',
 '<h2>What we would do next with a real lender</h2><ul><li>Run a small randomised trial of offer sizes, the only real cure for selection bias</li><li>Switch on the version that learns from each batch of outcomes</li><li>Have a person review borrowers declined for being late on their only loan</li></ul>']
deck = f'''<style>@page{{size:13.333in 7.5in;margin:0}}body{{margin:0;font:25px/1.4 Arial,D,sans-serif;color:#1c2b26}}section{{width:13.333in;height:7.5in;box-sizing:border-box;padding:.8in 1in;position:relative;break-after:page;overflow:hidden}}section:last-child{{break-after:auto}}
h1{{font-size:72px;margin:1.5in 0 .2in;color:{G}}}h2{{font-size:42px;margin:0 0 .45in;line-height:1.15}}.big{{font-size:36px}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:.7in;align-items:center}}.two img{{width:100%}}.t{{align-items:start;font-size:29px}}
.num{{font-size:110px;font-weight:700;margin:0;line-height:1;color:{RED}}}.g{{color:{G}}}.f{{position:absolute;bottom:.5in;left:1in;right:1in;font-size:19px;color:#55645e;margin:0}}img.w{{height:4.5in;display:block}}li{{margin:0 0 .3in;font-size:30px}}</style>''' + ''.join('<section>%s</section>' % s for s in slides)
for n, h in (('memo', memo), ('deck', deck)):
    with tempfile.NamedTemporaryFile('w', suffix='.html', encoding='utf-8', delete=False) as f:
        f.write('<!DOCTYPE html><meta charset="utf-8"><style>%s</style>%s' % (fonts, h))
    subprocess.run(['google-chrome', '--headless', '--no-sandbox', '--no-pdf-header-footer', '--print-to-pdf=%s' % (H / (n + '.pdf')), f.name], check=True, capture_output=True)
