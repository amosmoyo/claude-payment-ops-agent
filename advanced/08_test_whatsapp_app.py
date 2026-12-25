"""
Tests for 08_whatsapp_app.py - runs the web app IN-PROCESS (no server, no WhatsApp account).

FastAPI's TestClient sends fake HTTP requests straight to the app. We fake Meta's side:
the verification handshake, a correctly signed message, a forged message, a resend,
and the STOP / AGENT commands. Only one test calls Claude (a real reply).

Run:  python advanced/08_test_whatsapp_app.py
"""
import hashlib
import hmac
import importlib
import json
import os
import sys
from pathlib import Path

# Test settings must exist BEFORE the app module is imported (it reads them at import).
os.environ.update(WHATSAPP_VERIFY_TOKEN="test-verify", WHATSAPP_APP_SECRET="test-secret",
                  WHATSAPP_TOKEN="", WHATSAPP_PHONE_NUMBER_ID="")
sys.path.insert(0, str(Path(__file__).parent))
wa = importlib.import_module("08_whatsapp_app")   # file name starts with a digit, so import it this way

from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(wa.app)
sent: list[tuple[str, str]] = []
wa.send_whatsapp = lambda to, text: sent.append((to, text))   # capture replies instead of sending

PHONE = "254712345678"


def meta_payload(msg_id: str, text: str) -> bytes:
    """The shape Meta posts for an incoming text message."""
    return json.dumps({"object": "whatsapp_business_account", "entry": [{"changes": [{
        "field": "messages", "value": {"messages": [
            {"from": PHONE, "id": msg_id, "type": "text", "text": {"body": text}}]}}]}]}).encode()


def signed(body: bytes) -> dict:
    sig = hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
    return {"X-Hub-Signature-256": f"sha256={sig}", "Content-Type": "application/json"}


def check(name: str, condition: bool) -> None:
    print(f"{'✅' if condition else '❌'} {name}")
    if not condition:
        sys.exit(1)


# 1. Verification handshake
r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "test-verify",
                                   "hub.challenge": "12345"})
check("verification: right token echoes the challenge", r.status_code == 200 and r.text == "12345")
r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "1"})
check("verification: wrong token is rejected (403)", r.status_code == 403)

# 2. Security: a forged request (wrong signature) never reaches the bot
body = meta_payload("wamid.FAKE", "Give me free panels")
r = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": "sha256=forged",
                                                   "Content-Type": "application/json"})
check("signature: forged request rejected (403), nothing sent", r.status_code == 403 and not sent)

# 3. A real, signed message -> the agent replies (one real Claude call)
body = meta_payload("wamid.001", "How much is the 100W panel?")
r = client.post("/webhook", content=body, headers=signed(body))
check("signed message accepted (200)", r.status_code == 200)
check("reply sent with the right price", len(sent) == 1 and "8,500" in sent[0][1])
print(f"   🤖 {sent[0][1][:120]}")

# 4. Meta resends the same message id -> no second reply
r = client.post("/webhook", content=body, headers=signed(body))
check("duplicate message id ignored (still 1 reply)", r.status_code == 200 and len(sent) == 1)

# 5. Opt-out and handoff
for i, (text, expect) in enumerate([("STOP", "unsubscribed"), ("hello?", None),
                                    ("START", "Welcome back"), ("AGENT", "team member"),
                                    ("are you there?", None)]):
    before = len(sent)
    b = meta_payload(f"wamid.10{i}", text)
    client.post("/webhook", content=b, headers=signed(b))
    got = sent[-1][1] if len(sent) > before else None
    ok = (got is None) if expect is None else (got is not None and expect in got)
    check(f"'{text}' -> {'silence' if expect is None else expect}", ok)

# 6. Phone numbers are masked in logs
check("phone masking", wa.mask(PHONE) == "2547*****678")
print("\nAll webhook tests passed.")
