# Remediation log

Findings from this audit, with priority, root cause, fix and regression test. Earlier-session fixes (held-out batches, Postgres, console) are in `docs/evaluation.md`.

| ID | Pri | Finding | Root cause | Fix | Regression test |
|---|---|---|---|---|---|
| R1 | P1 | "last friday morning" booked the **coming** Friday | `parse_date` matched the weekday word and ignored the "last/previous/pichle" qualifier, silently turning a past date into a future one | `nlu.PAST_WEEKDAY` strips past-qualified weekdays; the bot now asks which day | `test_audit[d6]` |
| R2 | P1 | "haan nahi" ("yes, no") confirmed and wrote to the TMS | yes and no were evaluated independently; yes won | Contradictory short replies set `Intent.ambiguous`, clear yes/no, and the bot re-asks (benign "no problem/no worries" excluded) | `test_audit[y2]` and y1–y6 |
| R3 | P2 | Reminder/escalation claim was read-then-write | Two backend instances (or overlapping ticks) could both read `SCHEDULED` and both send | Single conditional `UPDATE … WHERE status='SCHEDULED'` / `escalated_at IS NULL`; act only if `rowcount == 1` | `test_concurrent_reminder_workers_send_exactly_one` |
| R4 | P2 | Operator PII reveal left no audit trail | `reveal=true` was a plain query flag | `PII_REVEALED` timeline event (rate-limited, PII-free) | `test_pii_reveal_is_audited_once_per_window` |
| R5 | P1 | Console open to anyone with the URL (anonymous policy edits, takeover, messaging, sync/quota burn, PII reveal) | Proxy injects the ops token for all visitors | Release 2: `CONSOLE_PASSWORD` + public read-only tier; actions and reveal need Basic auth (enabled in production) | verified locally and on the public URL, see `final-submission-readiness.md` |
| R10 | P1 | Hinglish/Hindi/Tamil address lead-ins ("mera address hai …") were written into the TMS address line, and "paas mein / nazdeek X" was not recognised as a landmark | `_CHATTER` and landmark patterns covered only English forms; found by the final live run, not by the 300 samples or earlier held-out sets | extended lead-in stripping and landmark prefixes/in-segment patterns | `test_address_leadin_and_landmark_written_cleanly` (6 cases) |
| R6 | P2 | Deployed commit could not be proven | `/health` had no build identity | `/health` now reports `commit` (`RENDER_GIT_COMMIT`) | verified live: `1dd837a2c604` |
| R7 | P2 | Live evaluation harness crossed midnight and mis-scored | Expected dates computed once per run; HTTP mode was documented but unimplemented | `--mode http` implemented; date computed per conversation; `--ids/--suffix` for targeted re-runs | 43 affected conversations re-run live: 42/42 |
| R8 | P2 | Pack README in repo was v1.0 (old sandbox host) | Never refreshed when v1.1 shipped | Replaced with the v1.1 README | n/a |
| R9 | P2 | Lost-response and concurrency were proven only against the fake TMS | — | Opt-in live tests against the real sandbox using a transport that forwards the write then drops the response | `tests/test_live_sandbox.py` (2 pass) |

## Items reviewed and left unchanged

* Resuming a finished conversation for the same AWB/NDR (instead of starting a second one) is deliberate: it prevents duplicate outreach and double bookings. An evaluator that reuses one AWB for several scripted conversations would see the earlier conversation's state; fresh AWBs per scenario are the safe pattern.
* STOP after a booking keeps the booking (see `security-review.md`).
* Per-process TMS limiter, single instance (see `architecture-review.md`).

## Not done

* Voice bonus.
* Automated browser tests for the console.
* A shared (multi-instance) rate limiter and a distributed per-conversation lock.
