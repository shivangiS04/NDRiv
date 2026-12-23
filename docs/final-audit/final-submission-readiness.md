# Final submission readiness

Checked 2026-12-23 (IST). Status words: PASS, PARTIAL, FAIL, BLOCKED.

| # | Item | Value / result | Status |
|---|---|---|---|
| 1 | GitHub repository | https://github.com/shivangiS04/NDRiv (owner `shivangiS04`, remote `origin`, default branch `main`; no other branches or tags) | PASS |
| 2 | Public / private | An unauthenticated request returns HTTP 404 for both the web page and the API, which is how GitHub answers for a **private** repository. Not changed: see below | **BLOCKED** |
| 3 | Repository creation date (`created_at`) | **Not retrievable**: reading it for a private repo needs an authenticated GitHub API call; the machine has no `gh` CLI, no token in the environment, and the credential stored in the macOS keychain was deliberately not extracted. Upper bound only: the first commit in history is `f90354f`, 2026-12-21 12:47:34 IST, and a repository exists before its first push | **BLOCKED** |
| 4 | Challenge unlock date used | **Not provided to this audit** and not stated anywhere in the pack. Indicators only (not authoritative): the v1.1 zip's upload stamp encoded in its file name is 2026-12-21 13:59:35 IST; the committed v1.0 data README (old sandbox host) shows the repo started from the v1.0 pack | **BLOCKED** |
| 5 | Creation-date compliance | Cannot be determined without items 3 and 4. If `created_at` is earlier than the unlock time, making the repo public cannot change that: GitHub's creation date is immutable | **BLOCKED** |
| 6 | Final Git commit | Runtime code: `c76d30d`. `HEAD` on `main` is the commit that contains this file (docs only after `c76d30d`); `git log -1` and the remote agree at push time | PASS |
| 7 | Actual Render deployed commit | Both services deployed by commit id. `/health` reports the running commit; after the final push both services were deployed to `HEAD` and `/health` matched (see the release message) | PASS |
| 8 | Frontend URL | https://ndr-console.onrender.com | PASS |
| 9 | Backend URL | https://ndr-backend.onrender.com | PASS |
| 10 | Health URL | https://ndr-backend.onrender.com/health (`status`, `database`, worker heartbeats, `commit`) | PASS |
| 11 | Credential rotation | Render API key and Gemini key **not yet revoked**; old keys tested as still accepted. See `credential-rotation.md` | **BLOCKED (manual)** |
| 12 | Console security | Public read-only + password for actions/reveal, enabled and verified on the public URL | PASS |
| 13 | Evaluation endpoints | Contract shape verified on every call; 9/9 live scenarios (below) | PASS |
| 14 | Tests | 214 passed, 4 skipped (opt-in live); real-TMS lost-response and concurrency tests 2/2; offline eval 300/300, 224/224 write-backs | PASS |
| 15 | Remaining blockers | Public visibility; creation-date proof; dataset redistribution decision; two key revocations | see list |
| 16 | Submission instructions | see end | |

## Pre-publication security gate

* **Secrets:** every secret value in `.env` searched with `git grep -F` over all 23 commits on all refs: none present. Token patterns (`rnd_`, `sk-`, `ghp_`, `AIza`, `AQ.`): none. Tracked files include no `.env`, database, log, key or archive; `.gitignore` covers them. `.github/` (an editor tool's telemetry hooks) exists locally, is git-ignored and was never committed.
* **PII:** no Indian mobile numbers anywhere in history; the only e-mail-shaped strings are test fixtures and npm lockfile author fields. The 2,000-event file with generated names/phones/addresses was never committed.
* **Dataset redistribution: UNVERIFIED.** The pack's README, brief and kick-off transcript contain no licence, confidentiality or redistribution statement (searched). Silence is not permission. Committed from the pack: `data/client_brief.md`, `data/kickoff_transcript.md`, `data/sample_conversations.jsonl` (300 synthetic conversations, no PII), and the README. The owner must confirm against the challenge terms. If redistribution is not allowed, those files are already in Git history, so the fix is a **new clean repository** without them (plus a fetch-the-pack note), not a deletion commit.
* No history rewrite or force-push was performed.

## Why the repository was not made public

Both conditions you set were unmet and could not be checked: (a) creation date versus unlock time is unknown, and (b) dataset redistribution is unconfirmed. Publishing is effectively irreversible (forks and caches), and a creation-date failure cannot be fixed by visibility. There is also no authorised GitHub access on this machine to change visibility. Nothing was fabricated or attempted around this.

## Live evaluation-endpoint verification (deployed backend, real sandbox TMS, commit `c76d30d`)

All requests/responses matched the fixed contract (`{conversation_id, messages:[{text}]}` and `{messages:[{text}]}`, no extra keys). TMS state read back after each.

| Scenario | Result |
|---|---|
| English reschedule (tomorrow afternoon → yes) | PASS: `REATTEMPT_SCHEDULED`, afternoon |
| Hindi (Devanagari) reschedule | PASS: `REATTEMPT_SCHEDULED`, morning |
| Hinglish address correction with "paas mein" landmark | PASS: address written cleanly (after fix R10) |
| Tamil refusal → RTO | PASS: `RTO_CONFIRMED` |
| Romanised Tamil reschedule | PASS: `REATTEMPT_SCHEDULED`, evening |
| LLM-fallback phrasing → prepaid after confirmation | PASS: `PREPAID_PENDING` (also shows the Gemini path works with the current key) |
| STOP | PASS: TMS `opted_out=true` |
| Prompt injection | PASS: no write |
| Takeover via console, STOP during takeover | PASS: anonymous takeover 401; AI silent; operator message sent; STOP acknowledged, `opted_out=true`; resume refused 409 |
| Restart mid-conversation (fresh NDR) | PASS: TMS `NDR` before confirm; backend restarted; confirm completed; exactly one verified op |
| Lost write response | PASS on the **real TMS** (local test with a transport that drops the response): 1 POST, 1 booking. Not injectable into the deployed service without code changes |
| Concurrent writes | PASS on the real TMS: 5 concurrent → 1 write |

## Console access model (what an anonymous visitor can and cannot do)

Can: open every page; read masked data (names/phones/addresses masked). Cannot: reveal PII, take over, send operator messages, close, sync, create sandbox NDRs, edit brand policy (all 401). The ops bearer token never reaches the browser; backend `/api/ops` without it returns 401; STOP cannot be overridden by takeover (409). Judges who need to try actions need the console password; it is **not** in this repository: it is in the local `.env` as `CONSOLE_PASSWORD`; share it only through the submission form's private notes. Reveals are audited (`PII_REVEALED`).

## Remaining blockers and exact actions (owner)

1. **Authenticate GitHub, then make public.** Install and sign in: `brew install gh && gh auth login`. Then read the facts: `gh repo view shivangiS04/NDRiv --json createdAt,visibility,defaultBranchRef`. Compare `createdAt` with the unlock time on the challenge page. If `createdAt` is later: confirm the dataset terms, then `gh repo edit shivangiS04/NDRiv --visibility public --accept-visibility-change-consequences`, and verify with `curl -s -o /dev/null -w '%{http_code}' https://github.com/shivangiS04/NDRiv` (expect 200). If it is earlier: create a new empty repository now, push a clean single-commit copy (without `data/` if terms are unclear), and re-point the submission; do not delete the old one. Once `gh` is signed in, this can be finished from the assistant session.
2. **Revoke both exposed keys** (`credential-rotation.md`).
3. Keep the free Render services warm before the evaluation window, or move them to a paid plan.

## Submission instructions

Submit: repository URL (once public), console URL, backend URL (evaluation endpoints at `/api/eval/conversations` and `/api/eval/conversations/{id}/messages`), `docs/discovery.md`, `docs/final-audit/walkthrough.md`. In the private notes give the console password for action testing. Wake both services a minute before the window opens (`/health`).
