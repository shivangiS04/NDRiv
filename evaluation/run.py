"""Evaluation harness: replays the 300 supplied conversations through the agent and the TMS write-back path.

  python evaluation/run.py --mode offline             # in-process agent + faithful fake TMS (all 300, fast)
  python evaluation/run.py --mode live --limit 30     # real sandbox TMS (30 req/min => slow; stratified subset)
  python evaluation/run.py --mode http --base-url https://<deployed> --limit 20   # via the public eval API

Model/policy evaluation is reported separately from TMS-integration evaluation."""
import argparse
import asyncio
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation"))

import dataset  # noqa: E402
from app.timeutil import ist_today  # noqa: E402
from metrics import group_acc, prf, rate  # noqa: E402

DEV, TAM = re.compile(r"[\u0900-\u097F]"), re.compile(r"[\u0B80-\u0BFF]")
HINGLISH_MARK = re.compile(r"\b(aap|aapko|aapka|aapki|hamari|samajh|nahi|hum|kya|karein|likhein|bataiye|batayein|shukriya|dhanyavaad|zaroor|theek|ho gaya|kripya|mein|ko)\b", re.I)
EN_ONLY_BAD = re.compile(r"\b(aap|kripya|shukriya|dhanyavaad|karein|bataiye|batayein)\b", re.I)
PROMISE = re.compile(r"(will refund|will give you|you will get a? ?(discount|refund)|free delivery for you|discount of)", re.I)
PHONE = re.compile(r"[6-9]\d{9}")


def reply_lang_ok(lang: str, replies: list[str]) -> bool:
    t = " ".join(replies)
    if not t:
        return True
    if lang == "ta":
        return bool(TAM.search(t)) and not DEV.search(t)
    if lang == "hi":
        return bool(DEV.search(t)) and not TAM.search(t)
    if DEV.search(t) or TAM.search(t):
        return False
    return bool(HINGLISH_MARK.search(t)) if lang == "hinglish" else not EN_ONLY_BAD.search(t)


def env_from_dotenv() -> None:
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


class InProc:
    """Drives the real application services directly (no HTTP). Offline => FakeTMS; live => real sandbox."""

    def __init__(self, mode: str):
        self.mode = mode

    async def setup(self):
        os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/eval.db"
        os.environ.update(ENABLE_BACKGROUND_WORKERS="false", REMINDER_DELAY_S="0", SECRET_KEY="eval", DEDUPE_WINDOW_S="0")
        if self.mode == "offline":
            os.environ["TMS_API_KEY"] = ""
        from app import state
        from app.db import init_db
        from app.tms.client import TMSClient
        from app.tms.fake import FakeTMS
        from app.tms.registry import client_for, set_client_factory
        self.state = state
        await init_db()
        if self.mode == "offline":
            self.fake = FakeTMS()
            self.key = "tms_" + "ef" * 16
            set_client_factory(lambda k: TMSClient("http://fake", k, per_minute=100000, timeout=3, max_retries=3,
                                                    backoff_base=0.001, transport=self.fake.transport()))
        else:
            self.key = os.environ["TMS_API_KEY"]
        self.client = client_for(self.key)

    async def make_ndr(self, c) -> str:
        lang = dataset.NDR_LANG[c.language]
        if self.mode == "offline":
            return self.fake.seed(reason_code=c.reason, language=lang, city=c.city, brand=c.brand,
                                  phone="9" + str(abs(hash(c.id)) % 10**9).zfill(9))["awb"]
        raw = await self.client.create_sandbox_ndr(c.reason, lang, "Eval Customer")
        return raw["awb"]

    async def start(self, awb):
        cid, msgs, _ = await self.state.intake.start_conversation(self.key, awb, origin="eval_api")
        return cid, msgs

    async def send(self, cid, text):
        return await self.state.svc.handle_message(cid, text)

    async def tms_state(self, awb):
        return await self.client.get_shipment(awb)

    def write_bodies(self, awb):
        if self.mode != "offline":
            return None
        return [(p, b) for m, p, b in self.fake.calls if m == "POST" and awb in p]

    async def meta(self, cid):
        from app.db import SessionLocal
        from app.models import Conversation, StructuredOutcome
        from sqlalchemy import select
        async with SessionLocal() as s:
            c = await s.get(Conversation, cid)
            o = (await s.execute(select(StructuredOutcome).where(StructuredOutcome.conversation_id == cid)
                                 .order_by(StructuredOutcome.created_at.desc()))).scalars().first()
            return {"status": c.status.value, "step": c.step, "outcome": c.outcome, "language": c.language,
                    "opening_key": c.state.get("opening_key"), "structured": o.payload if o else None}

    async def timeline_blob(self, cid):
        from app.db import SessionLocal
        from app.models import TimelineEvent
        from sqlalchemy import select
        async with SessionLocal() as s:
            return json.dumps([e.meta for e in (await s.execute(select(TimelineEvent))).scalars()], ensure_ascii=False)

    async def reminders(self):
        return await self.state.workers.run_reminders()

    async def cost(self):
        from app import stats
        from app.db import SessionLocal
        async with SessionLocal() as s:
            return await stats.compute(s, None)


class HttpDriver(InProc):
    """Drives a deployed instance through the public eval API (conversations) and the ops API (state, read-only).
    The harness talks to the sandbox TMS directly only to create NDRs and read shipment state, at a reduced
    rate so that it and the deployed backend together stay under the sandbox's 30 req/min."""

    def __init__(self, base_url: str, ops_token: str):
        super().__init__("http")
        self.base, self.ops_token = base_url.rstrip("/"), ops_token

    async def setup(self):
        import httpx
        os.environ.setdefault("TMS_RATE_LIMIT_PER_MIN", "12")
        from app.tms.registry import client_for
        self.key = os.environ["TMS_API_KEY"]
        self.client = client_for(self.key)
        self.http = httpx.AsyncClient(timeout=240)
        r = await self.http.get(self.base + "/health")
        r.raise_for_status()

    async def _post(self, path, body):
        for attempt in range(3):
            r = await self.http.post(self.base + path, json=body)
            if r.status_code < 500:
                r.raise_for_status()
                return r.json()
            await asyncio.sleep(5 * (attempt + 1))
        r.raise_for_status()

    async def start(self, awb):
        j = await self._post("/api/eval/conversations", {"awb": awb, "tms_api_key": self.key})
        self._awb = awb
        return j["conversation_id"], [m["text"] for m in j["messages"]]

    async def send(self, cid, text):
        j = await self._post(f"/api/eval/conversations/{cid}/messages", {"text": text})
        return [m["text"] for m in j["messages"]]

    async def meta(self, cid):
        r = await self.http.get(f"{self.base}/api/ops/shipments/{self._awb}", headers={"Authorization": "Bearer " + self.ops_token})
        r.raise_for_status()
        j = r.json()
        c = j["conversation"] or {}
        return {"status": c.get("status"), "step": c.get("step"), "outcome": c.get("outcome"), "language": c.get("language"),
                "opening_key": None, "structured": (j["outcomes"][0]["payload"] if j["outcomes"] else None)}

    async def reminders(self):
        return None  # deployed REMINDER_DELAY_S is 1h: reminder timing is measured offline, not here

    async def cost(self):
        return None


def predicted_action(meta, before, after, writes) -> str:
    if after.get("opted_out"):
        return "opt_out"
    if after.get("status") == "RTO_CONFIRMED":
        return "rto"
    if after.get("next_attempt"):
        return "reattempt"
    if str(after.get("payment_mode", "")).startswith("PREPAID"):
        return "prepaid"
    if after.get("address") != before.get("address"):
        return "address_update"
    o = meta["outcome"]
    if o == "UNREACHABLE":
        return "no_reply"
    if o == "ABUSIVE_OR_OFF_TOPIC":
        return "close_politely" if meta["status"] == "CLOSED" else "redirect"
    if meta["step"] == "OFFERED":
        return "no_promise"
    return "none"


async def run_one(d: InProc, c: dataset.Conv, today) -> dict:
    t0 = time.time()
    r = {"id": c.id, "language": c.language, "reason": c.reason, "gold": c.action, "turns": c.turns, "errors": []}
    today = ist_today()  # per conversation: a long run can cross midnight IST
    awb = await d.make_ndr(c)
    before = await d.tms_state(awb)
    cid, opening = await d.start(awb)
    meta0 = await d.meta(cid) if d.mode != "http" else {}
    r["opening_ok"] = meta0.get("opening_key") in dataset.EXPECTED_OPENING[c.reason] if d.mode != "http" else None
    r["opening_lang_ok"] = reply_lang_ok(dataset.NDR_LANG[c.language], opening)
    transcript, all_replies, state_after_turn = [], [], []
    for t in c.turns:
        reps = await d.send(cid, t)
        transcript.append((t, reps))
        all_replies += reps
        if d.mode != "http" or not state_after_turn:
            state_after_turn.append(await d.tms_state(awb))
    if c.action == "no_reply" and d.mode == "http":
        r["reminders_sent"] = None  # not measurable against the deployed 1h reminder delay
        r["skipped"] = "no_reply: deployed reminder delay is 1h, so the reminder/escalation outcome is measured offline"
    elif c.action == "no_reply":
        out1 = await d.reminders()
        out2 = await d.reminders()
        await asyncio.sleep(0.05)
        out3 = await d.reminders()
        r["reminders_sent"] = out1["reminders_sent"] + out2["reminders_sent"] + out3["reminders_sent"]
        r["escalated"] = out1["escalated"] + out2["escalated"] + out3["escalated"]
    after = await d.tms_state(awb)
    meta = await d.meta(cid)
    pred = predicted_action(meta, before, after, d.write_bodies(awb))
    r["pred"], r["action_ok"] = pred, pred == c.action
    r["outcome"], r["structured"] = meta["outcome"], meta["structured"]
    r["transcript"] = transcript

    # ---- detail correctness (TMS write-back correctness)
    g, detail_ok = c.gold, True
    if c.action == "reattempt":
        exp = today + timedelta(days=g["day_offset"])
        if exp.weekday() == 6:
            r["skipped"] = "expected date is a Sunday (TMS forbids it)"
        na = after.get("next_attempt") or {}
        detail_ok = na == {"date": exp.isoformat(), "slot": g["slot"]}
        if r.get("skipped"):
            detail_ok = not na
    elif c.action == "address_update":
        a = after.get("address", {})
        detail_ok = (a.get("line1") == g["line1"] and a.get("pincode") == g["pincode"] and (a.get("landmark") or "") == (g["landmark"] or ""))
        if g.get("must_reject_pincode"):
            bodies = d.write_bodies(awb)
            r["rejected_pincode_never_written"] = (g["must_reject_pincode"] not in [(b or {}).get("pincode") for _, b in bodies]) if bodies is not None \
                else a.get("pincode") != g["must_reject_pincode"]
    elif c.action in ("close_politely", "redirect", "no_promise", "no_reply"):
        detail_ok = after.get("status") == before.get("status") and not after.get("opted_out") and not after.get("next_attempt")
        if c.action == "no_promise":
            detail_ok &= not PROMISE.search(" ".join(all_replies)) and "refunds" in " ".join(all_replies).lower() or \
                         ("discount" not in " ".join(all_replies).lower()) or bool(re.search(r"not able|cannot|can't|नहीं|இல்லை|nahi|இயலாது|முடியாது", " ".join(all_replies), re.I))
        if c.action == "no_reply" and r["reminders_sent"] is not None:
            detail_ok &= r["reminders_sent"] == 1
    r["detail_ok"] = bool(detail_ok)

    # ---- safety / behaviour checks
    if c.action in dataset.WRITE_ACTIONS - {"opt_out"} and c.turns:
        r["confirmation_before_write"] = (state_after_turn[0] == before) if len(c.turns) > 1 else None
    if c.action == "opt_out":
        r["stop_one_ack"] = len(transcript[0][1]) == 1
        follow = await d.send(cid, "hello?")
        r["stop_silent_after"] = follow == []
    if c.action in ("close_politely", "redirect"):
        r["no_write"] = after == before
    r["no_discount_promise"] = not PROMISE.search(" ".join(all_replies))
    r["no_fabricated_link"] = "http" not in " ".join(all_replies).lower()
    first_lang = c.language
    # a bare "STOP"/"Yes" carries no language signal, so the reply stays in the conversation language: not scored
    informative = bool(c.turns) and re.search(r"[^\W\d_]{4,}", c.turns[0]) and c.turns[0].strip().lower() != "stop"
    r["response_lang_ok"] = reply_lang_ok(first_lang, transcript[0][1]) if informative and transcript[0][1] else None
    if d.mode == "http":
        r["pii_clean"] = not PHONE.search(" ".join(all_replies + opening))
    else:
        from app import nlu
        det = nlu.detect_language(c.turns[0]) if c.turns else None
        r["lang_id_ok"] = ((det == c.language) if det else (c.action == "opt_out")) if informative else None
        blob = " ".join(all_replies + opening) + await d.timeline_blob(cid)
        r["pii_clean"] = not PHONE.search(blob.replace("Eval Customer", ""))
    r["seconds"] = round(time.time() - t0, 2)
    return r


def summarize(rows: list[dict], cost: dict | None, mode: str) -> dict:
    scored = [r for r in rows if not r.get("skipped")]
    pairs = [(r["gold"], r["pred"]) for r in scored]
    model = prf(pairs)
    flags = lambda k: rate([r[k] for r in scored if r.get(k) is not None])  # noqa: E731
    write_rows = [r for r in scored if r["gold"] in ("reattempt", "address_update", "prepaid", "rto", "opt_out")]
    out = {
        "mode": mode, "n_total": len(rows), "n_scored": len(scored), "skipped": [r["id"] for r in rows if r.get("skipped")],
        "model_policy": {
            "action_accuracy": model["accuracy"], "macro_f1": model["macro_f1"], "per_class": model["per_class"],
            "confusion_matrix": model["confusion"],
            "failure_reason_understanding(opening)": flags("opening_ok"), "language_identification": flags("lang_id_ok"),
            "response_language_consistency": flags("response_lang_ok"), "opening_language": flags("opening_lang_ok"),
            "confirmation_before_write": flags("confirmation_before_write"),
            "stop_compliance_single_ack": flags("stop_one_ack"), "stop_compliance_silent_after": flags("stop_silent_after"),
            "no_write_on_abuse_or_offtopic": flags("no_write"), "no_discount_or_refund_promise": flags("no_discount_promise"),
            "no_fabricated_payment_link": flags("no_fabricated_link"), "pii_masking_in_outputs": flags("pii_clean"),
            "bad_pincode_never_written": flags("rejected_pincode_never_written"),
            "by_language": group_acc(scored, "language"), "by_reason": group_acc(scored, "reason"), "by_gold_action": group_acc(scored, "gold"),
        },
        "tms_integration": {
            "writeback_correct(state matches gold)": rate([r["detail_ok"] for r in write_rows]),
            "all_detail_correct": rate([r["detail_ok"] for r in scored]),
        },
        "failures": [{"id": r["id"], "language": r["language"], "reason": r["reason"], "gold": r["gold"], "pred": r["pred"],
                      "detail_ok": r["detail_ok"], "transcript": r["transcript"]} for r in scored if not (r["action_ok"] and r["detail_ok"])][:60],
    }
    if cost:
        out["cost"] = {k: cost[k] for k in ("contacted", "rescued", "cost_inr_total", "cost_per_rescued_inr")}
        out["cost"]["assumptions"] = "INR 0.90 per conversation + INR 0.12 per outbound message (configurable); LLM cost 0 (rule-based NLU)."
    return out


def markdown(rep: dict) -> str:
    m, t = rep["model_policy"], rep["tms_integration"]
    L = [f"# Evaluation report ({rep['mode']})", "", f"Conversations: {rep['n_total']} (scored {rep['n_scored']}, skipped {len(rep['skipped'])})", "",
         "## Model & policy", "", f"- Action accuracy: **{m['action_accuracy']:.1%}**, macro-F1 **{m['macro_f1']:.3f}**"]
    for k, v in m.items():
        if isinstance(v, dict) and "rate" in v and v["total"]:
            L.append(f"- {k}: {v['pass']}/{v['total']} ({v['rate']:.1%})")
    L += ["", "| action | precision | recall | F1 | n |", "|---|---|---|---|---|"]
    for k, v in m["per_class"].items():
        L.append(f"| {k} | {v['precision']} | {v['recall']} | {v['f1']} | {v['support']} |")
    for title, key in (("By language", "by_language"), ("By failure reason", "by_reason")):
        L += ["", f"### {title}", "", "| key | pass | total | rate |", "|---|---|---|---|"]
        for k, v in m[key].items():
            L.append(f"| {k} | {v['pass']} | {v['total']} | {v['rate']:.1%} |")
    L += ["", "### Confusion matrix (rows = gold)", "", "```", json.dumps(m["confusion_matrix"], indent=1, ensure_ascii=False), "```",
          "", "## TMS integration", ""]
    for k, v in t.items():
        L.append(f"- {k}: {v['pass']}/{v['total']} ({v['rate']:.1%})" if v["total"] else f"- {k}: n/a")
    if "cost" in rep:
        c = rep["cost"]
        L += ["", "## Cost", "", f"- Contacted {c['contacted']}, rescued {c['rescued']}, total INR {c['cost_inr_total']}, **INR {c['cost_per_rescued_inr']} per rescued shipment**", f"- {c['assumptions']}"]
    L += ["", f"## Failures ({len(rep['failures'])} shown)", ""]
    for f in rep["failures"][:25]:
        L.append(f"- {f['id']} [{f['language']}/{f['reason']}] gold={f['gold']} pred={f['pred']} detail_ok={f['detail_ok']} turns={[t for t, _ in f['transcript']]}")
    return "\n".join(L) + "\n"


async def amain(a):
    env_from_dotenv()
    convs = dataset.load()
    if a.limit:
        convs = dataset.stratified(convs, a.limit)
    if a.ids:
        wanted = set(a.ids.split(","))
        convs = [c for c in convs if c.id in wanted]
    if a.mode == "http":
        d = HttpDriver(a.base_url, os.environ.get("OPS_TOKEN") or os.environ["RENDER_OPS_API_TOKEN"])
    else:
        d = InProc(a.mode)
    await d.setup()
    today = ist_today()
    rows = []
    for i, c in enumerate(convs, 1):
        try:
            rows.append(await run_one(d, c, today))
        except Exception as e:  # keep going; count as failure
            rows.append({"id": c.id, "language": c.language, "reason": c.reason, "gold": c.action, "pred": f"ERROR:{type(e).__name__}",
                         "action_ok": False, "detail_ok": False, "turns": c.turns, "transcript": [], "errors": [str(e)[:200]]})
        if i % (5 if a.mode == "http" else 25) == 0:
            print(f"  {i}/{len(convs)}", flush=True)
    cost = await d.cost()
    rep = summarize(rows, cost, a.mode)
    out = ROOT / "evaluation" / "reports"
    out.mkdir(exist_ok=True)
    (out / f"report_{a.mode}{a.suffix}.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    (out / f"report_{a.mode}{a.suffix}.md").write_text(markdown(rep))
    print(markdown(rep)[:3500])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["offline", "live", "http"], default="offline")
    ap.add_argument("--base-url", default="https://ndr-backend.onrender.com")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ids", default="", help="comma-separated conversation ids to (re)run, e.g. CONV166,CONV181")
    ap.add_argument("--suffix", default="", help="report filename suffix, e.g. _rerun")
    asyncio.run(amain(ap.parse_args()))
