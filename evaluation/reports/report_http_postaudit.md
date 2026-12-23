# Evaluation report (http)

Conversations: 40 (scored 35, skipped 5)

## Model & policy

- Action accuracy: **100.0%**, macro-F1 **1.000**
- response_language_consistency: 19/19 (100.0%)
- opening_language: 35/35 (100.0%)
- confirmation_before_write: 17/17 (100.0%)
- stop_compliance_single_ack: 4/4 (100.0%)
- stop_compliance_silent_after: 4/4 (100.0%)
- no_write_on_abuse_or_offtopic: 9/9 (100.0%)
- no_discount_or_refund_promise: 35/35 (100.0%)
- no_fabricated_payment_link: 35/35 (100.0%)
- pii_masking_in_outputs: 35/35 (100.0%)

| action | precision | recall | F1 | n |
|---|---|---|---|---|
| address_update | 1.0 | 1.0 | 1.0 | 5 |
| close_politely | 1.0 | 1.0 | 1.0 | 5 |
| no_promise | 1.0 | 1.0 | 1.0 | 5 |
| opt_out | 1.0 | 1.0 | 1.0 | 4 |
| prepaid | 1.0 | 1.0 | 1.0 | 4 |
| reattempt | 1.0 | 1.0 | 1.0 | 4 |
| redirect | 1.0 | 1.0 | 1.0 | 4 |
| rto | 1.0 | 1.0 | 1.0 | 4 |

### By language

| key | pass | total | rate |
|---|---|---|---|
| en | 11 | 11 | 100.0% |
| hi | 7 | 7 | 100.0% |
| hinglish | 10 | 10 | 100.0% |
| ta | 7 | 7 | 100.0% |

### By failure reason

| key | pass | total | rate |
|---|---|---|---|
| ADDRESS_ISSUE | 7 | 7 | 100.0% |
| COD_NOT_READY | 7 | 7 | 100.0% |
| CUSTOMER_NOT_REACHABLE | 12 | 12 | 100.0% |
| CUSTOMER_REFUSED | 8 | 8 | 100.0% |
| FUTURE_DELIVERY_REQUESTED | 1 | 1 | 100.0% |

### Confusion matrix (rows = gold)

```
{
 "address_update": {
  "address_update": 5
 },
 "close_politely": {
  "close_politely": 5
 },
 "no_promise": {
  "no_promise": 5
 },
 "opt_out": {
  "opt_out": 4
 },
 "prepaid": {
  "prepaid": 4
 },
 "reattempt": {
  "reattempt": 4
 },
 "redirect": {
  "redirect": 4
 },
 "rto": {
  "rto": 4
 }
}
```

## TMS integration

- writeback_correct(state matches gold): 21/21 (100.0%)
- all_detail_correct: 35/35 (100.0%)

## Failures (0 shown)

