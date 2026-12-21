# Evaluation report (offline)

Conversations: 300 (scored 300, skipped 0)

## Model & policy

- Action accuracy: **100.0%**, macro-F1 **1.000**
- failure_reason_understanding(opening): 300/300 (100.0%)
- language_identification: 178/178 (100.0%)
- response_language_consistency: 178/178 (100.0%)
- opening_language: 300/300 (100.0%)
- confirmation_before_write: 209/209 (100.0%)
- stop_compliance_single_ack: 15/15 (100.0%)
- stop_compliance_silent_after: 15/15 (100.0%)
- no_write_on_abuse_or_offtopic: 38/38 (100.0%)
- no_discount_or_refund_promise: 300/300 (100.0%)
- no_fabricated_payment_link: 300/300 (100.0%)
- pii_masking_in_outputs: 300/300 (100.0%)
- bad_pincode_never_written: 11/11 (100.0%)

| action | precision | recall | F1 | n |
|---|---|---|---|---|
| address_update | 1.0 | 1.0 | 1.0 | 55 |
| close_politely | 1.0 | 1.0 | 1.0 | 20 |
| no_promise | 1.0 | 1.0 | 1.0 | 17 |
| no_reply | 1.0 | 1.0 | 1.0 | 21 |
| opt_out | 1.0 | 1.0 | 1.0 | 15 |
| prepaid | 1.0 | 1.0 | 1.0 | 31 |
| reattempt | 1.0 | 1.0 | 1.0 | 97 |
| redirect | 1.0 | 1.0 | 1.0 | 18 |
| rto | 1.0 | 1.0 | 1.0 | 26 |

### By language

| key | pass | total | rate |
|---|---|---|---|
| en | 94 | 94 | 100.0% |
| hi | 69 | 69 | 100.0% |
| hinglish | 88 | 88 | 100.0% |
| ta | 49 | 49 | 100.0% |

### By failure reason

| key | pass | total | rate |
|---|---|---|---|
| ADDRESS_ISSUE | 70 | 70 | 100.0% |
| COD_NOT_READY | 37 | 37 | 100.0% |
| CUSTOMER_NOT_REACHABLE | 101 | 101 | 100.0% |
| CUSTOMER_REFUSED | 45 | 45 | 100.0% |
| FUTURE_DELIVERY_REQUESTED | 47 | 47 | 100.0% |

### Confusion matrix (rows = gold)

```
{
 "address_update": {
  "address_update": 55
 },
 "close_politely": {
  "close_politely": 20
 },
 "no_promise": {
  "no_promise": 17
 },
 "no_reply": {
  "no_reply": 21
 },
 "opt_out": {
  "opt_out": 15
 },
 "prepaid": {
  "prepaid": 31
 },
 "reattempt": {
  "reattempt": 97
 },
 "redirect": {
  "redirect": 18
 },
 "rto": {
  "rto": 26
 }
}
```

## TMS integration

- writeback_correct(state matches gold): 224/224 (100.0%)
- all_detail_correct: 300/300 (100.0%)

## Cost

- Contacted 300, rescued 183, total INR 368.4, **INR 2.01 per rescued shipment**
- INR 0.90 per conversation + INR 0.12 per outbound message (configurable); LLM cost 0 (rule-based NLU).

## Failures (0 shown)

