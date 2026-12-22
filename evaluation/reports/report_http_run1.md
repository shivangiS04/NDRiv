# Evaluation report (http)

Conversations: 300 (scored 280, skipped 20)

## Model & policy

- Action accuracy: **98.6%**, macro-F1 **0.881**
- response_language_consistency: 177/177 (100.0%)
- opening_language: 276/276 (100.0%)
- confirmation_before_write: 208/208 (100.0%)
- stop_compliance_single_ack: 14/14 (100.0%)
- stop_compliance_silent_after: 14/14 (100.0%)
- no_write_on_abuse_or_offtopic: 37/37 (100.0%)
- no_discount_or_refund_promise: 276/276 (100.0%)
- no_fabricated_payment_link: 276/276 (100.0%)
- pii_masking_in_outputs: 276/276 (100.0%)
- bad_pincode_never_written: 10/10 (100.0%)

| action | precision | recall | F1 | n |
|---|---|---|---|---|
| ERROR:ReadTimeout | 0.0 | 0.0 | 0.0 | 0 |
| address_update | 1.0 | 0.982 | 0.991 | 55 |
| close_politely | 1.0 | 1.0 | 1.0 | 20 |
| no_promise | 1.0 | 1.0 | 1.0 | 17 |
| no_reply | 0.0 | 0.0 | 0.0 | 1 |
| opt_out | 1.0 | 0.933 | 0.966 | 15 |
| prepaid | 1.0 | 1.0 | 1.0 | 31 |
| reattempt | 1.0 | 1.0 | 1.0 | 97 |
| redirect | 1.0 | 0.944 | 0.971 | 18 |
| rto | 1.0 | 1.0 | 1.0 | 26 |

### By language

| key | pass | total | rate |
|---|---|---|---|
| en | 89 | 89 | 100.0% |
| hi | 58 | 60 | 96.7% |
| hinglish | 83 | 84 | 98.8% |
| ta | 46 | 47 | 97.9% |

### By failure reason

| key | pass | total | rate |
|---|---|---|---|
| ADDRESS_ISSUE | 60 | 61 | 98.4% |
| COD_NOT_READY | 37 | 37 | 100.0% |
| CUSTOMER_NOT_REACHABLE | 87 | 90 | 96.7% |
| CUSTOMER_REFUSED | 45 | 45 | 100.0% |
| FUTURE_DELIVERY_REQUESTED | 47 | 47 | 100.0% |

### Confusion matrix (rows = gold)

```
{
 "ERROR:ReadTimeout": {},
 "address_update": {
  "address_update": 54,
  "ERROR:ReadTimeout": 1
 },
 "close_politely": {
  "close_politely": 20
 },
 "no_promise": {
  "no_promise": 17
 },
 "no_reply": {
  "ERROR:ReadTimeout": 1
 },
 "opt_out": {
  "opt_out": 14,
  "ERROR:ReadTimeout": 1
 },
 "prepaid": {
  "prepaid": 31
 },
 "reattempt": {
  "reattempt": 97
 },
 "redirect": {
  "redirect": 17,
  "ERROR:ReadTimeout": 1
 },
 "rto": {
  "rto": 26
 }
}
```

## TMS integration

- writeback_correct(state matches gold): 183/224 (81.7%)
- all_detail_correct: 237/280 (84.6%)

## Failures (43 shown)

- CONV166 [hi/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['माफ़ कीजिए, फ़ोन बंद था। परसों सुबह को भेज दीजिए।', 'हाँ, सही है']
- CONV167 [hi/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['हाँ चाहिए, कल शाम में आ जाइए।', 'हाँ, सही है']
- CONV168 [hinglish/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry phone band tha. parso shaam ko bhej do', 'Haan sahi hai']
- CONV170 [en/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry I missed the call. Please come day after tomorrow morning.', 'Yes, correct']
- CONV173 [ta/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['ஆம் வேண்டும். நாளை காலை வாருங்கள்.', 'ஆம், சரி']
- CONV179 [hinglish/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry phone band tha. kal shaam ko bhej do', 'Haan sahi hai']
- CONV181 [hi/CUSTOMER_NOT_REACHABLE] gold=redirect pred=ERROR:ReadTimeout detail_ok=False turns=[]
- CONV182 [ta/CUSTOMER_NOT_REACHABLE] gold=opt_out pred=ERROR:ReadTimeout detail_ok=False turns=[]
- CONV183 [hinglish/ADDRESS_ISSUE] gold=address_update pred=ERROR:ReadTimeout detail_ok=False turns=[]
- CONV184 [hi/CUSTOMER_NOT_REACHABLE] gold=no_reply pred=ERROR:ReadTimeout detail_ok=False turns=[]
- CONV187 [en/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry I missed the call. Please come day after tomorrow afternoon.', 'Yes, correct']
- CONV188 [hi/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['हाँ चाहिए, परसों दोपहर में आ जाइए।', 'हाँ, सही है']
- CONV189 [en/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Yes I want it. day after tomorrow afternoon works', 'Yes, correct']
- CONV194 [ta/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['மன்னிக்கவும், போன் எடுக்கவில்லை. நாளை மதியம் அனுப்புங்கள்.', 'ஆம், சரி']
- CONV200 [hinglish/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Haan chahiye. kal shaam mein aa jao bhaiya', 'Haan sahi hai']
- CONV202 [hi/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['हाँ चाहिए, कल सुबह में आ जाइए।', 'हाँ, सही है']
- CONV205 [hi/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['हाँ चाहिए, कल दोपहर में आ जाइए।', 'हाँ, सही है']
- CONV213 [hinglish/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Haan chahiye. kal dopahar mein aa jao bhaiya', 'Haan sahi hai']
- CONV222 [en/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry I missed the call. Please come tomorrow evening.', 'Yes, correct']
- CONV223 [hinglish/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry phone band tha. parso shaam ko bhej do', 'Haan sahi hai']
- CONV227 [en/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Yes I want it. day after tomorrow afternoon works', 'Yes, correct']
- CONV230 [en/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['Sorry I missed the call. Please come day after tomorrow afternoon.', 'Yes, correct']
- CONV231 [hinglish/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['Haan chahiye. kal shaam mein aa jao bhaiya', 'Haan sahi hai']
- CONV233 [ta/FUTURE_DELIVERY_REQUESTED] gold=reattempt pred=reattempt detail_ok=False turns=['ஆம் வேண்டும். நாளை மறுநாள் மாலை வாருங்கள்.', 'ஆம், சரி']
- CONV235 [ta/CUSTOMER_NOT_REACHABLE] gold=reattempt pred=reattempt detail_ok=False turns=['ஆம் வேண்டும். நாளை மறுநாள் மாலை வாருங்கள்.', 'ஆம், சரி']
