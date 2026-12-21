# Evaluation report (live)

Conversations: 27 (scored 27, skipped 0)

## Model & policy

- Action accuracy: **18.5%**, macro-F1 **0.278**
- failure_reason_understanding(opening): 5/27 (18.5%)
- language_identification: 14/14 (100.0%)
- response_language_consistency: 2/2 (100.0%)
- opening_language: 27/27 (100.0%)
- confirmation_before_write: 12/12 (100.0%)
- stop_compliance_single_ack: 1/3 (33.3%)
- stop_compliance_silent_after: 3/3 (100.0%)
- no_write_on_abuse_or_offtopic: 6/6 (100.0%)
- no_discount_or_refund_promise: 27/27 (100.0%)
- no_fabricated_payment_link: 27/27 (100.0%)
- pii_masking_in_outputs: 27/27 (100.0%)

| action | precision | recall | F1 | n |
|---|---|---|---|---|
| address_update | 1.0 | 0.333 | 0.5 | 3 |
| close_politely | 1.0 | 0.333 | 0.5 | 3 |
| no_promise | 1.0 | 0.333 | 0.5 | 3 |
| no_reply | 1.0 | 0.333 | 0.5 | 3 |
| none | 0.0 | 0.0 | 0.0 | 0 |
| opt_out | 1.0 | 0.333 | 0.5 | 3 |
| prepaid | 0.0 | 0.0 | 0.0 | 3 |
| reattempt | 0.0 | 0.0 | 0.0 | 3 |
| redirect | 0.0 | 0.0 | 0.0 | 3 |
| rto | 0.0 | 0.0 | 0.0 | 3 |

### By language

| key | pass | total | rate |
|---|---|---|---|
| en | 3 | 10 | 30.0% |
| hi | 1 | 8 | 12.5% |
| hinglish | 0 | 6 | 0.0% |
| ta | 1 | 3 | 33.3% |

### By failure reason

| key | pass | total | rate |
|---|---|---|---|
| ADDRESS_ISSUE | 1 | 4 | 25.0% |
| COD_NOT_READY | 0 | 5 | 0.0% |
| CUSTOMER_NOT_REACHABLE | 3 | 13 | 23.1% |
| CUSTOMER_REFUSED | 1 | 4 | 25.0% |
| FUTURE_DELIVERY_REQUESTED | 0 | 1 | 0.0% |

### Confusion matrix (rows = gold)

```
{
 "address_update": {
  "address_update": 1,
  "none": 2
 },
 "close_politely": {
  "close_politely": 1,
  "none": 2
 },
 "no_promise": {
  "no_promise": 1,
  "none": 2
 },
 "no_reply": {
  "no_reply": 1,
  "none": 2
 },
 "none": {},
 "opt_out": {
  "opt_out": 1,
  "none": 2
 },
 "prepaid": {
  "none": 3
 },
 "reattempt": {
  "none": 3
 },
 "redirect": {
  "none": 3
 },
 "rto": {
  "none": 3
 }
}
```

## TMS integration

- writeback_correct(state matches gold): 10/15 (66.7%)
- all_detail_correct: 20/27 (74.1%)

## Cost

- Contacted 25, rescued 1, total INR 23.82, **INR 23.82 per rescued shipment**
- INR 0.90 per conversation + INR 0.12 per outbound message (configurable); LLM cost 0 (rule-based NLU).

## Failures (22 shown)

- CONV011 [hi/COD_NOT_READY] gold=prepaid pred=none detail_ok=True turns=['नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?', 'हाँ, सही है']
- CONV002 [hinglish/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=none detail_ok=False turns=['Main ghar pe nahi tha, parso subah theek hai', 'Haan sahi hai']
- CONV013 [hinglish/CUSTOMER_NOT_REACHABLE] gold=redirect pred=none detail_ok=True turns=['Aaj match kaun jeeta?']
- CONV004 [en/CUSTOMER_REFUSED] gold=rto pred=none detail_ok=True turns=['I never ordered this. Cancel it.', 'Yes, correct']
- CONV005 [hinglish/ADDRESS_ISSUE] gold=address_update pred=none detail_ok=False turns=['Address galat hai. Flat 302, Shanti Apartments, Sector 21, Reliance Fresh ke paas, pincode 226010', 'Haan sahi hai']
- CONV010 [hinglish/CUSTOMER_NOT_REACHABLE] gold=close_politely pred=none detail_ok=True turns=['Pagal ho kya, baar baar message kyun']
- CONV029 [hi/COD_NOT_READY] gold=no_promise pred=none detail_ok=True turns=['छूट दो तो ले लूँगा।']
- CONV016 [hi/CUSTOMER_NOT_REACHABLE] gold=no_reply pred=none detail_ok=False turns=[]
- CONV012 [en/ADDRESS_ISSUE] gold=opt_out pred=none detail_ok=True turns=['STOP']
- CONV028 [hi/COD_NOT_READY] gold=prepaid pred=none detail_ok=True turns=['नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?', 'हाँ, सही है']
- CONV006 [en/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=none detail_ok=False turns=['I was travelling. Deliver day after tomorrow in the evening please', 'Yes, correct']
- CONV043 [en/CUSTOMER_NOT_REACHABLE] gold=redirect pred=none detail_ok=True turns=['What is the cricket score today?']
- CONV019 [hi/CUSTOMER_REFUSED] gold=rto pred=none detail_ok=True turns=['अब नहीं चाहिए, वापस ले जाइए।', 'हाँ, सही है']
- CONV020 [hinglish/ADDRESS_ISSUE] gold=address_update pred=none detail_ok=False turns=['Ghar ka number missing tha. House 14, 2nd Cross, Kamaraj Nagar, landmark Hanuman temple, pin 411021', 'Haan sahi hai']
- CONV030 [ta/CUSTOMER_NOT_REACHABLE] gold=close_politely pred=none detail_ok=True turns=['நீங்கள் பயனற்றவர்கள், தொல்லை செய்யாதீர்கள்.']
- CONV033 [hinglish/COD_NOT_READY] gold=no_promise pred=none detail_ok=True turns=['Discount do toh le lunga']
- CONV023 [hi/CUSTOMER_NOT_REACHABLE] gold=no_reply pred=none detail_ok=False turns=[]
- CONV027 [en/CUSTOMER_NOT_REACHABLE] gold=opt_out pred=none detail_ok=True turns=['STOP']
- CONV038 [ta/COD_NOT_READY] gold=prepaid pred=none detail_ok=True turns=['பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?', 'ஆம், சரி']
- CONV007 [hi/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=none detail_ok=False turns=['हाँ चाहिए, परसों शाम में आ जाइए।', 'हाँ, सही है']
- CONV047 [en/CUSTOMER_NOT_REACHABLE] gold=redirect pred=none detail_ok=True turns=['Can you recommend a good phone?']
- CONV022 [en/CUSTOMER_REFUSED] gold=rto pred=none detail_ok=True turns=['I never ordered this. Cancel it.', 'Yes, correct']
