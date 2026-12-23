# Deployment verification

## Environment

| Item | Value |
|---|---|
| Backend | https://ndr-backend.onrender.com (Render web service, Docker, free plan, region Oregon) |
| Console | https://ndr-console.onrender.com (Render web service, Docker, free plan) |
| Database | Render Postgres 16 (`ndr-db`, free tier, expires 2027-01-20, after the 27 Dec deadline) |
| Auto-deploy | on, from `main` of the GitHub repository |
| Secrets | Render environment (TMS key, Gemini key, ops token, secret key); none in Git |

## Deployed commit vs release commit

The running commit is `1dd837a2c604` (shown by `/health`). The release commit `e2cbcc9` differs from it only in documentation, the v1.1 data README and an evaluation report: `git diff --name-only 1dd837a e2cbcc9` lists no file under `backend/`, `frontend/` or `render.yaml`. Render rebuilds a service only when files under its root directory change, so no redeploy was triggered, and the deployed runtime is byte-identical to the released runtime.

## Verified after pushing commit `1dd837a2c604`

1. Render deploy status `live` for both services, deploy commit = `1dd837a`.
2. `GET /health` → `status ok`, `database ok`, `commit 1dd837a2c604`, heartbeats for `sync`, `reminders`, `recovery`. (A build or a health check alone is not accepted as proof: the checks below exercised the real paths.)
3. Evaluator endpoints over HTTPS against the real sandbox TMS: Hinglish reschedule, Tamil reschedule, STOP, takeover with STOP override, duplicate-message replay, same-AWB restart. TMS state read back after each.
4. Stratified live eval (40 conversations): 35/35 scored correct, 21/21 write-backs correct.
5. Backend restart earlier in the day: logs show a new process; the in-flight conversation completed with exactly one verified write.
6. Console: `/` 200; `/api/ops/overview` 200 via the proxy; the backend rejects `/api/ops/*` without the token (401).
7. Migrations: Alembic ran on boot (14 tables); backend logs `database ready (postgresql)`.

## Known deployment limits

* **Free tier sleeps after ~15 min idle** (cold start ≈ 1 min): wake the console/backend before the evaluation window, or move both services to a paid plan (the `render.yaml` Blueprint specifies `starter` and a paid Postgres).
* Reminders and the periodic sync only run while the instance is awake.
* One backend instance (per-process rate limiter).
* The console is public read-only (masked data); actions and PII reveal need `CONSOLE_PASSWORD`. See `final-submission-readiness.md`.

## Repository release status

* Branch `main`, remote `origin` = `github.com/shivangiS04/NDRiv`. Local and remote commit are compared at release time (see final report).
* **Blocker for the repository owner:** an unauthenticated request for the repository returns 404 (private). The challenge requires a **public** repository created after the brief unlocked. Visibility and creation date cannot be changed or verified with the access available here; the first commit in this repository's history should be checked against the unlock date on GitHub.
