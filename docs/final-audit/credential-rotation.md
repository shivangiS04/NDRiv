# Credential rotation report

Last updated 2026-12-23. **No credential value appears in this file or anywhere in the repository.**

Two credentials were pasted into the development chat and are treated as compromised. Neither can be revoked by the automation available to this project: Render API keys are managed only in the Render dashboard, and Gemini keys only in Google AI Studio under the account owner's Google login. Neither provider offers an API for a key to revoke itself. Both rotations are therefore **manual and still outstanding**.

| Credential | Category | Old revoked? | Replacement configured? | Services affected | Functional verification | Remaining manual action |
|---|---|---|---|---|---|---|
| Render API key | Deployment control (used only by the developer's tooling) | **No**: tested 2026-12-23, the old key is still accepted by the Render API | No (not needed by any running service) | None of the running services read it; it is not an environment variable on either service and no CI uses it | n/a | Revoke in the Render dashboard (steps below). Create a new key only if you want to keep using API tooling. |
| Gemini API key | LLM fallback classifier (`LLM_API_KEY`) | **No**: tested 2026-12-23, the old key is still accepted by the Gemini API | No | `ndr-backend` (environment variable `LLM_API_KEY`) | The fallback path works with the current key (live scenario "LLM fallback → prepaid" passed on commit `c76d30d`) | Rotate in AI Studio, then apply with the helper below. |

Other credentials, none exposed in chat: the TMS sandbox key (Render env + local `.env` only), `OPS_API_TOKEN`, `SECRET_KEY` and the console password (generated, Render env + local `.env` only). A scan of all 23 commits on every ref found none of these values in Git history.

## Manual procedure: Render API key

1. Render dashboard → Account Settings → **API Keys**.
2. Find the key created for this project and click **Revoke**. Do not touch other keys.
3. Nothing needs reconfiguring: the services do not use it. (Deploys come from the GitHub integration.)
4. Verify revocation: a request with the old key to `https://api.render.com/v1/owners` must return HTTP 401.

## Manual procedure: Gemini API key (do these in order)

1. Google AI Studio → **API keys**. Create a **new** key (restrict it to the Generative Language API if the console offers restrictions).
2. Open the local `.env` and replace the value of `LLM_API_KEY` with the new key. Do not paste it into chat, a commit or a screenshot.
3. In Render → `ndr-backend` → **Environment**, set `LLM_API_KEY` to the new key and save (this redeploys), or use **Manual Deploy → Deploy latest commit**.
4. Back in AI Studio, **delete the old key**.
5. Verify the old key is dead: a chat-completions request to the Gemini endpoint with the old key must now return HTTP 400/401/403 instead of 200.
6. Verify the product path: a COD-not-ready conversation that says "can I just pay on my phone instead" should propose switching to prepaid and ask for confirmation.

Until step 4 is done the exposed key remains usable by anyone who saw it. It is a free-tier key, so the exposure is limited to quota abuse and prompts sent with it, but it must still be revoked.

## Why this is not marked complete

Revocation is irreversible and account-bound; it was not performed because no authenticated access to the Render dashboard or Google account exists in this environment. Status for both rows is **NOT DONE (manual action required)**.
