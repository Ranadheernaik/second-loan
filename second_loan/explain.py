"""Three plain sentences in English and Hindi: the decision, the main reason, and what the borrower can do.

The reason is not a guess. We rerun the policy with one fact changed at a time (no late days, no open loan, higher
income, longer record) and name the fact that would have raised the offer most.
"""
from .policy import choose_amount


def rs(x):
    """Indian digit grouping: 125000 -> 1,25,000"""
    s = str(int(round(x)))
    head, tail = s[:-3], s[-3:]
    parts = []
    while head:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ','.join(parts + [tail])


def what_if(f):
    """Rerun the policy with one fact changed at a time. Returns [(name, offer after the change)]."""
    tests = []
    if f['written_off']:
        tests.append(('written_off', dict(written_off=False)))
    if f['active']:
        tests.append(('active', dict(active=False, owed=0.0)))
    if f['late'] > 2:
        tests.append(('late', dict(late=0)))
    if f['income'] <= 0:
        tests.append(('no_income', dict(income=22000.0)))
    else:
        tests.append(('income', dict(income=2 * f['income'])))
    tests.append(('record', dict(proven=2 * f['proven'], last=2 * f['last'], paid=2 * f['paid'],
                                 n_closed=f['n_closed'] + 1, n_clean=f['n_clean'] + 1)))
    return [(name, choose_amount({**f, **change})['amount']) for name, change in tests]


def main_reason(f, amount, changes=None):
    changes = what_if(f) if changes is None else changes
    name, x = max(changes, key=lambda c: c[1])      # ties go to the more serious fact, which is listed first
    if x > amount:
        return name
    # Several things hold the offer back together: name the most serious one present.
    return changes[0][0] if changes[0][0] != 'income' else 'record'


def explain(f, amount, tenure, changes=None):
    a, q = rs(amount), rs(f['ask'])
    days, n = int(f['late_all']), f['n_closed']
    if amount >= f['ask']:
        if tenure != f['tenure']:
            en1 = 'You can have the full Rs %s you asked for, spread over %d months instead of %d so that each instalment is smaller.' % (a, tenure, f['tenure'])
            hi1 = 'आपको माँगी गई पूरी राशि ₹%s मिल सकती है, और किस्त छोटी रखने के लिए इसे %d की जगह %d महीनों में बाँटा गया है।' % (a, f['tenure'], tenure)
        else:
            en1 = 'You can have the full Rs %s you asked for, over %d month%s.' % (a, tenure, '' if tenure == 1 else 's')
            hi1 = 'आपको माँगी गई पूरी राशि ₹%s, %d %s के लिए मिल सकती है।' % (a, tenure, 'महीने' if tenure == 1 else 'महीनों')
        return (' '.join([en1, 'Your past repayments and the income you told us support this amount.',
                          'It can help you ask for more next time if you pay each instalment by its due date and finish this loan before asking for another.']),
                ' '.join([hi1, 'आपके पिछले भुगतान और आपकी बताई आय इस राशि के लिए ठीक हैं।',
                          'हर किस्त तय तारीख तक चुकाना और नया लोन माँगने से पहले यह लोन पूरा करना, अगली बार ज़्यादा राशि माँगने में आपकी मदद कर सकता है।']))
    if amount > 0:
        en1 = 'We can offer Rs %s over %d month%s now, which is less than the Rs %s you asked for.' % (a, tenure, '' if tenure == 1 else 's', q)
        hi1 = 'अभी हम आपको %d %s के लिए ₹%s दे सकते हैं, जो आपके माँगे ₹%s से कम है।' % (tenure, 'महीने' if tenure == 1 else 'महीनों', a, q)
    else:
        en1 = 'We cannot offer the Rs %s loan you asked for right now.' % q
        hi1 = 'आपने जो ₹%s का लोन माँगा है, वह हम अभी नहीं दे सकते।' % q
    if amount > 0:
        late_en = 'If you take this loan, keep the money ready a few days early and pay each instalment by its due date, which can help when you ask for more next time.'
        late_hi = 'अगर आप यह लोन लेते हैं, तो पैसे कुछ दिन पहले से तैयार रखें और हर किस्त तय तारीख तक दें, इससे अगली बार ज़्यादा राशि माँगने में मदद मिल सकती है।'
        rec_en = 'If you take this loan, paying each instalment by its due date adds to your record, which can help when you ask for more next time.'
        rec_hi = 'अगर आप यह लोन लेते हैं, तो हर किस्त तय तारीख तक देने से आपका रिकॉर्ड बेहतर होता है, और इससे अगली बार ज़्यादा राशि माँगने में मदद मिल सकती है।'
    else:
        late_en = 'Pay any other loan or bill you have by its due date before you apply again, and tell us if the late days we have recorded look wrong.'
        late_hi = 'दोबारा आवेदन करने से पहले अपने बाकी लोन और बिल तय तारीख तक चुकाएँ, और अगर देरी के दिन गलत दर्ज लगें तो हमें बताएँ।'
        rec_en = 'You can apply again for an amount closer to what you have repaid before.'
        rec_hi = 'आप पहले चुकाई गई राशि के आसपास की रकम के लिए दोबारा आवेदन कर सकते हैं।'
    r = main_reason(f, amount, changes)
    en, hi = {
        'written_off': (
            ['The main reason is that one of your earlier loans is recorded as not fully repaid.',
             'You can ask us to check that record, pay what is still due on it, and then apply again.'],
            ['मुख्य कारण यह है कि आपके एक पुराने लोन का पूरा भुगतान दर्ज नहीं है।',
             'आप हमसे वह रिकॉर्ड जाँचने को कह सकते हैं, उसकी बाकी राशि चुका सकते हैं और फिर दोबारा आवेदन कर सकते हैं।']),
        'active': (
            ['The main reason is that you are still repaying another loan, and two instalments at once can be hard to manage.',
             'Finish the loan you have now, paying each instalment by its due date, and then ask again.'],
            ['मुख्य कारण यह है कि आपका एक और लोन अभी चल रहा है, और एक साथ दो किस्तें चुकाना मुश्किल हो सकता है।',
             'पहले अपना मौजूदा लोन हर किस्त तय तारीख तक देकर पूरा करें, फिर दोबारा आवेदन करें।']),
        'late': (
            ['The main reason is that an instalment on an earlier loan was paid %d days late.' % days,
             late_en],
            ['मुख्य कारण यह है कि पहले के एक लोन की किस्त %d दिन देर से चुकाई गई थी।' % days,
             late_hi]),
        'no_income': (
            ['The main reason is that we do not have your monthly income, so we cannot tell what instalment is comfortable for you.',
             'Add your income in the app and apply again.'],
            ['मुख्य कारण यह है कि हमारे पास आपकी मासिक आय की जानकारी नहीं है, इसलिए हम नहीं जान सकते कि कितनी किस्त आपके लिए आसान होगी।',
             'ऐप में अपनी आय जोड़ें और फिर से आवेदन करें।']),
        'income': (
            ['The main reason is that the instalment for the full amount would take a large part of the monthly income you told us.',
             'Next time you can ask for a smaller amount or more months to repay, and update your income in the app if it has gone up.'],
            ['मुख्य कारण यह है कि पूरी राशि की किस्त आपकी बताई मासिक आय का बड़ा हिस्सा ले लेती।',
             'अगली बार आप कम राशि या चुकाने के लिए ज़्यादा महीने माँग सकते हैं, और आय बढ़ी हो तो ऐप में उसे अपडेट कर सकते हैं।']),
        'record': (
            ['The main reason is that this is a big step up from the Rs %s you have repaid before.' % rs(f['proven'])
             if f['ask'] > 1.2 * f['proven'] else 'The main reason is that we have seen only a short repayment record from you so far.',
             rec_en],
            ['मुख्य कारण यह है कि यह राशि आपके पहले चुकाए ₹%s के लोन से काफ़ी ज़्यादा है।' % rs(f['proven'])
             if f['ask'] > 1.2 * f['proven'] else 'मुख्य कारण यह है कि अभी हमारे पास आपके भुगतान का छोटा ही रिकॉर्ड है।',
             rec_hi]),
    }[r]
    return ' '.join([en1] + en), ' '.join([hi1] + hi)
