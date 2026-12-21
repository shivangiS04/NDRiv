"""In-process fake of the Dellivery TMS sandbox, built from probed behaviour (see docs/discovery.md).
Supports failure injection (500s, timeouts, lost write responses, 429) for tests and the offline evaluation."""
import json
import re
import uuid
from datetime import datetime, timedelta, timezone

import httpx

from ..timeutil import IST, ist_today


class FakeTMS:
    def __init__(self, today=None):
        self.ndrs: dict[str, dict] = {}
        self.ships: dict[str, dict] = {}
        self.idem: dict[str, dict] = {}
        self.calls: list[tuple[str, str, dict | None]] = []
        self.write_calls: list[tuple[str, str]] = []  # (path, idempotency-key)
        self.fail_plan: list[tuple[str, str, object]] = []  # (method, path-substring, action)
        self.rate_429_next = 0
        self.today = today
        self.unserviceable = {"999999"}

    # ---------------------------------------------------------------- seeding
    def seed(self, reason_code="CUSTOMER_NOT_REACHABLE", language=None, name="Test Customer", city="Mumbai",
             pincode="400013", awb=None, phone="9876500001", remark=None, brand="Wakefit") -> dict:
        awb = awb or "DLVT" + uuid.uuid4().hex[:8].upper()
        remarks = {"CUSTOMER_NOT_REACHABLE": "Phone switched off, no answer at door",
                   "FUTURE_DELIVERY_REQUESTED": "Customer asked to come later", "COD_NOT_READY": "Customer did not have cash",
                   "ADDRESS_ISSUE": "Pincode mismatch", "CUSTOMER_REFUSED": "Refused at door"}
        ndr = {"ndr_id": "NDRT" + uuid.uuid4().hex[:8].upper(), "awb": awb, "brand": brand, "reason_code": reason_code,
               "courier_remark": remark or remarks.get(reason_code, "Other"), "attempt_no": 1,
               "attempted_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"), "payment_mode": "COD",
               "cod_amount": 499, "customer": {"name": name, "phone": phone, "preferred_language": language},
               "address": {"line1": "108, Civil Lines", "city": city, "pincode": pincode},
               "items": [{"sku": "SKU1", "name": "Kurta", "qty": 1}]}
        self.ndrs[awb] = ndr
        self.ships[awb] = {"awb": awb, "brand": brand, "status": "NDR", "payment_mode": "COD", "cod_amount": 499,
                           "address": dict(ndr["address"]), "next_attempt": None, "opted_out": False, "payment_link": None,
                           "timeline": [{"at": ndr["attempted_at"], "event": "DELIVERY_FAILED", "detail": reason_code}]}
        return ndr

    def _today(self):
        return self.today or ist_today()

    # ---------------------------------------------------------------- failure injection
    def fail(self, method: str, path_part: str, action) -> None:
        """action: int status | 'timeout' | 'lose_response' (apply write, then time out)."""
        self.fail_plan.append((method, path_part, action))

    def _take_plan(self, method: str, path: str):
        for i, (m, p, a) in enumerate(self.fail_plan):
            if m == method and p in path:
                self.fail_plan.pop(i)
                return a
        return None

    # ---------------------------------------------------------------- transport
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _json(self, status, body, headers=None):
        return httpx.Response(status, json=body, headers=headers or {})

    def _err(self, status, code, msg):
        return self._json(status, {"error": {"code": code, "message": msg}})

    def _handle(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path
        body = json.loads(req.content) if req.content else None
        self.calls.append((req.method, path + ("?" + req.url.query.decode() if req.url.query else ""), body))
        if not req.headers.get("authorization", "").startswith("Bearer tms_"):
            return self._err(401, "UNAUTHORIZED", "bad key")
        if self.rate_429_next > 0:
            self.rate_429_next -= 1
            return httpx.Response(429, json={"error": {"code": "RATE_LIMITED", "message": "slow down"}}, headers={"Retry-After": "0"})
        plan = self._take_plan(req.method, path)
        if isinstance(plan, int):
            return self._err(plan, "UPSTREAM", "flaky")
        if plan == "timeout":
            raise httpx.ReadTimeout("simulated timeout", request=req)
        q = dict(req.url.params)
        if req.method == "GET" and path == "/v1/ndr":
            rows = [n for n in self.ndrs.values() if (not q.get("awb") or n["awb"] == q["awb"])
                    and ((self.ships[n["awb"]]["status"] == "NDR") == (q.get("status", "open") == "open"))]
            pp, pg = int(q.get("per_page", 50)), int(q.get("page", 1))
            chunk = rows[(pg - 1) * pp: pg * pp]
            return self._json(200, {"data": chunk, "page": pg, "per_page": pp, "total": len(rows),
                                    "next_page": pg + 1 if pg * pp < len(rows) else None})
        m = re.fullmatch(r"/v1/pincodes/(\w+)", path)
        if m:
            p = m.group(1)
            ok = bool(re.fullmatch(r"[1-8]\d{5}", p))
            return self._json(200, {"pincode": p, "valid": ok, "serviceable": ok and p not in self.unserviceable})
        m = re.fullmatch(r"/v1/shipments/([\w-]+)", path)
        if m and req.method == "GET":
            s = self.ships.get(m.group(1))
            return self._json(200, s) if s else self._err(404, "NOT_FOUND", "No such shipment")
        m = re.fullmatch(r"/v1/shipments/([\w-]+)/(reattempt|address|payment-mode|rto|opt-out)", path)
        if m and req.method == "POST":
            awb, kind = m.groups()
            key = req.headers.get("idempotency-key")
            self.write_calls.append((path, key or ""))
            if awb not in self.ships:
                return self._err(404, "NOT_FOUND", "No such shipment")
            if key and key in self.idem:
                return self._json(200, self.idem[key], {"Idempotent-Replay": "true"})
            err = self._apply(self.ships[awb], kind, body or {})
            if err:
                return err
            resp = {k: v for k, v in self.ships[awb].items() if k not in ("timeline", "brand", "cod_amount")}
            if key:
                self.idem[key] = resp
            if plan == "lose_response":
                raise httpx.ReadTimeout("response lost after success", request=req)
            return self._json(200, resp)
        return self._err(404, "NOT_FOUND", "route")

    def _apply(self, s: dict, kind: str, b: dict):
        now = datetime.now(timezone.utc).isoformat()
        if kind == "reattempt":
            try:
                d = datetime.strptime(b["date"], "%Y-%m-%d").date()
            except Exception:
                return self._err(422, "BAD_DATE", "date must be YYYY-MM-DD")
            t = self._today()
            if d < t or d > t + timedelta(days=3) or d.weekday() == 6 or b.get("slot") not in ("morning", "afternoon", "evening"):
                return self._err(422, "BAD_DATE", f"date must be between {t} and {t + timedelta(days=3)}")
            s["status"], s["next_attempt"] = "REATTEMPT_SCHEDULED", {"date": b["date"], "slot": b["slot"]}
            s["timeline"].append({"at": now, "event": "REATTEMPT_SCHEDULED", "detail": f"{b['date']} {b['slot']}"})
        elif kind == "address":
            if not re.fullmatch(r"\d{6}", str(b.get("pincode", ""))):
                return self._err(422, "BAD_PINCODE", "pincode must be 6 digits")
            if b["pincode"] in self.unserviceable or not re.fullmatch(r"[1-8]\d{5}", b["pincode"]):
                return self._err(422, "UNSERVICEABLE", "pincode not served")
            s["address"] = {k: b.get(k) for k in ("line1", "landmark", "city", "pincode")}
            s["timeline"].append({"at": now, "event": "ADDRESS_UPDATED", "detail": b["line1"]})
        elif kind == "payment-mode":
            s["payment_mode"] = "PREPAID_PENDING"
            s["payment_link"] = f"https://pay.dellivery.example/{s['awb']}"
        elif kind == "rto":
            s["status"] = "RTO_CONFIRMED"
        elif kind == "opt-out":
            s["opted_out"] = True
        return None
