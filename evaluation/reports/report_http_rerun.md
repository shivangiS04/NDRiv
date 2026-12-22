# Evaluation report (http)

Conversations: 43 (scored 42, skipped 1)

## Model & policy

- Action accuracy: **100.0%**, macro-F1 **1.000**
- response_language_consistency: 25/25 (100.0%)
- opening_language: 42/42 (100.0%)
- confirmation_before_write: 40/40 (100.0%)
- stop_compliance_single_ack: 1/1 (100.0%)
- stop_compliance_silent_after: 1/1 (100.0%)
- no_write_on_abuse_or_offtopic: 1/1 (100.0%)
- no_discount_or_refund_promise: 42/42 (100.0%)
- no_fabricated_payment_link: 42/42 (100.0%)
- pii_masking_in_outputs: 42/42 (100.0%)
- bad_pincode_never_written: 1/1 (100.0%)

| action | precision | recall | F1 | n |
|---|---|---|---|---|
| address_update | 1.0 | 1.0 | 1.0 | 1 |
| opt_out | 1.0 | 1.0 | 1.0 | 1 |
| reattempt | 1.0 | 1.0 | 1.0 | 39 |
| redirect | 1.0 | 1.0 | 1.0 | 1 |

### By language

| key | pass | total | rate |
|---|---|---|---|
| en | 13 | 13 | 100.0% |
| hi | 8 | 8 | 100.0% |
| hinglish | 12 | 12 | 100.0% |
| ta | 9 | 9 | 100.0% |

### By failure reason

| key | pass | total | rate |
|---|---|---|---|
| ADDRESS_ISSUE | 1 | 1 | 100.0% |
| CUSTOMER_NOT_REACHABLE | 23 | 23 | 100.0% |
| FUTURE_DELIVERY_REQUESTED | 18 | 18 | 100.0% |

### Confusion matrix (rows = gold)

```
{
 "address_update": {
  "address_update": 1
 },
 "opt_out": {
  "opt_out": 1
 },
 "reattempt": {
  "reattempt": 39
 },
 "redirect": {
  "redirect": 1
 }
}
```

## TMS integration

- writeback_correct(state matches gold): 41/41 (100.0%)
- all_detail_correct: 42/42 (100.0%)

## Failures (0 shown)

