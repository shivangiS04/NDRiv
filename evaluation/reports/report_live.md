# Evaluation report (live)

Conversations: 27 (scored 27, skipped 0)

## Model & policy

- Action accuracy: **100.0%**, macro-F1 **1.000**
- failure_reason_understanding(opening): 27/27 (100.0%)
- language_identification: 14/14 (100.0%)
- response_language_consistency: 14/14 (100.0%)
- opening_language: 27/27 (100.0%)
- confirmation_before_write: 12/12 (100.0%)
- stop_compliance_single_ack: 3/3 (100.0%)
- stop_compliance_silent_after: 3/3 (100.0%)
- no_write_on_abuse_or_offtopic: 6/6 (100.0%)
- no_discount_or_refund_promise: 27/27 (100.0%)
- no_fabricated_payment_link: 27/27 (100.0%)
- pii_masking_in_outputs: 27/27 (100.0%)

| action | precision | recall | F1 | n |
|---|---|---|---|---|
| address_update | 1.0 | 1.0 | 1.0 | 3 |
| close_politely | 1.0 | 1.0 | 1.0 | 3 |
| no_promise | 1.0 | 1.0 | 1.0 | 3 |
| no_reply | 1.0 | 1.0 | 1.0 | 3 |
| opt_out | 1.0 | 1.0 | 1.0 | 3 |
| prepaid | 1.0 | 1.0 | 1.0 | 3 |
| reattempt | 1.0 | 1.0 | 1.0 | 3 |
| redirect | 1.0 | 1.0 | 1.0 | 3 |
| rto | 1.0 | 1.0 | 1.0 | 3 |

### By language

| key | pass | total | rate |
|---|---|---|---|
| en | 10 | 10 | 100.0% |
| hi | 8 | 8 | 100.0% |
| hinglish | 6 | 6 | 100.0% |
| ta | 3 | 3 | 100.0% |

### By failure reason

| key | pass | total | rate |
|---|---|---|---|
| ADDRESS_ISSUE | 4 | 4 | 100.0% |
| COD_NOT_READY | 5 | 5 | 100.0% |
| CUSTOMER_NOT_REACHABLE | 13 | 13 | 100.0% |
| CUSTOMER_REFUSED | 4 | 4 | 100.0% |
| FUTURE_DELIVERY_REQUESTED | 1 | 1 | 100.0% |

### Confusion matrix (rows = gold)

```
{
 "address_update": {
  "address_update": 3
 },
 "close_politely": {
  "close_politely": 3
 },
 "no_promise": {
  "no_promise": 3
 },
 "no_reply": {
  "no_reply": 3
 },
 "opt_out": {
  "opt_out": 3
 },
 "prepaid": {
  "prepaid": 3
 },
 "reattempt": {
  "reattempt": 3
 },
 "redirect": {
  "redirect": 3
 },
 "rto": {
  "rto": 3
 }
}
```

## TMS integration

- writeback_correct(state matches gold): 15/15 (100.0%)
- all_detail_correct: 27/27 (100.0%)

## Cost

- Contacted 27, rescued 9, total INR 32.22, **INR 3.58 per rescued shipment**
- INR 0.90 per conversation + INR 0.12 per outbound message (configurable); LLM cost 0 (rule-based NLU).

## Failures (0 shown)

