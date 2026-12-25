"""
Gap 9 + 10 - DEPLOYMENT: the WhatsApp bot as a web service (FastAPI)
=====================================================================
Everything so far ran in my terminal. A real bot is a WEB SERVICE that Meta calls
whenever a customer sends a WhatsApp message:

    Customer ──WhatsApp──> Meta Cloud API ──POST /webhook──> THIS APP ──> agent (rag_demo)
                                         <──send message─── THIS APP <──  reply

This file is the SKELETON of the end-to-end project (Phase 2). It has the production
pieces a demo skips:

  1. GET  /webhook  - Meta's one-time VERIFICATION handshake (hub.verify_token)
  2. POST /webhook  - incoming messages, with:
       - SIGNATURE CHECK  (X-Hub-Signature-256): prove the request really came from Meta
       - FAST 200 reply, work in the background (Meta resends if you're slow)
       - DEDUPLICATION by message id (so a resend doesn't get two replies)
       - MEMORY PER PHONE NUMBER (each customer has their own history)
       - STOP / START opt-out, and AGENT = hand over to a human
       - PHONE NUMBERS MASKED in logs (customer data is personal data)
  3. POST /chat     - a simple JSON endpoint to test the bot locally without WhatsApp

Settings come from environment variables (put them in .env, never in code):
    WHATSAPP_VERIFY_TOKEN     any secret string you also type into Meta's dashboard
    WHATSAPP_APP_SECRET       from your Meta app (used to check signatures)
    WHATSAPP_TOKEN            access token for SENDING messages (optional for local tests)
    WHATSAPP_PHONE_NUMBER_ID  your WhatsApp business number id (optional for local tests)

Run locally:   uvicorn 08_whatsapp_app:app --reload --app-dir advanced
Test locally:  python advanced/08_test_whatsapp_app.py
Go live:       expose it with ngrok/cloudflared, paste the https URL into Meta's dashboard.

IN-MEMORY = DEMO ONLY: the dicts below vanish on restart and don't work with several
servers. Production: a database or Redis for history, seen ids and opt-outs.
"""
import hashlib
import hmac
import json
import logging
import os

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

import common  # noqa: F401  (loads .env, UTF-8, shop bot path)
from rag_demo import answer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("whatsapp")

VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
WA_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
GRAPH_VERSION = "v23.0"          # Meta Graph API version - check Meta's docs for the current one
MAX_HISTORY = 20                 # keep chats small (03_memory_summary.py shows the better way)

app = FastAPI(title="SunPoa Solar WhatsApp bot")

# ---- demo-only state (use a database/Redis in production) ----
histories: dict[str, list] = {}  # phone -> conversation messages
seen_ids: set[str] = set()       # message ids already handled (dedup)
opted_out: set[str] = set()      # phones that sent STOP
with_human: set[str] = set()     # phones handed over to a person


def mask(phone: str) -> str:
    """254712345678 -> 2547*****678. Never log full customer numbers."""
    return phone[:4] + "*" * max(0, len(phone) - 7) + phone[-3:]


def signature_ok(raw_body: bytes, header: str | None) -> bool:
    """Meta signs each request: 'sha256=' + HMAC-SHA256(app secret, raw body).
    We recompute it and compare. compare_digest avoids timing attacks."""
    if not APP_SECRET or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def trim(history: list) -> list:
    """Keep the last MAX_HISTORY messages, cutting only at a plain user text message
    (never between a tool_use and its tool_result)."""
    if len(history) <= MAX_HISTORY:
        return history
    for i in range(len(history) - MAX_HISTORY, len(history)):
        m = history[i]
        if m["role"] == "user" and isinstance(m["content"], str):
            return history[i:]
    return []


def send_whatsapp(to: str, text: str) -> None:
    """Send a reply through the WhatsApp Cloud API. Without credentials, just log it."""
    if not (WA_TOKEN and PHONE_NUMBER_ID):
        log.info("(no WhatsApp credentials - would send to %s): %s", mask(to), text[:80])
        return
    r = httpx.post(
        f"https://graph.facebook.com/{GRAPH_VERSION}/{PHONE_NUMBER_ID}/messages",
        headers={"Authorization": f"Bearer {WA_TOKEN}"},
        json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}},
        timeout=15,
    )
    if r.status_code >= 400:
        log.error("send failed %s: %s", r.status_code, r.text[:200])


def handle_message(phone: str, text: str) -> str | None:
    """The bot's brain for one customer message. Returns the reply (or None = stay silent)."""
    command = text.strip().upper()

    # Opt-out rules first: a customer who said STOP gets no more bot messages.
    if command == "STOP":
        opted_out.add(phone)
        return "You've been unsubscribed. Send START any time to chat again."
    if command == "START":
        opted_out.discard(phone)
        with_human.discard(phone)
        return "Welcome back to SunPoa Solar! How can I help? ☀️"
    if phone in opted_out:
        return None
    if command in {"AGENT", "HUMAN"}:
        with_human.add(phone)
        log.info("HANDOFF: %s wants a person", mask(phone))   # production: notify the team / open a ticket
        return "Sure, I've asked a team member to take over. They'll reply here shortly. 🙏"
    if phone in with_human:
        return None   # a person is handling this chat now; the bot stays quiet

    # Normal path: the RAG agent, with this customer's own history.
    reply, sources, new_history = answer(text, histories.get(phone, []), verbose=False)
    histories[phone] = trim(new_history)
    log.info("replied to %s (sources: %s)", mask(phone), sources)
    return reply


def process_and_send(phone: str, text: str) -> None:
    """Runs in the BACKGROUND after we've already told Meta '200 OK'."""
    try:
        reply = handle_message(phone, text)
        if reply:
            send_whatsapp(phone, reply)
    except Exception:
        log.exception("failed to handle message from %s", mask(phone))
        send_whatsapp(phone, "Sorry, something went wrong on our side. Please try again in a moment.")


# ------------------------------------------------------------------ endpoints
@app.get("/webhook")
def verify(mode: str = Query(alias="hub.mode", default=""),
           token: str = Query(alias="hub.verify_token", default=""),
           challenge: str = Query(alias="hub.challenge", default="")):
    """Meta calls this once when you register the webhook. Echo the challenge if the token matches."""
    if mode == "subscribe" and VERIFY_TOKEN and hmac.compare_digest(token, VERIFY_TOKEN):
        return PlainTextResponse(challenge)
    raise HTTPException(status_code=403, detail="verification failed")


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks):
    raw = await request.body()                       # the RAW bytes: needed for the signature
    if not signature_ok(raw, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="bad signature")

    payload = json.loads(raw)
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                if msg.get("id") in seen_ids:        # Meta resent it: already handled
                    continue
                seen_ids.add(msg.get("id"))
                if msg.get("type") != "text":        # images, voice notes... not handled yet
                    background.add_task(send_whatsapp, msg["from"],
                                        "Sorry, I can only read text messages for now. 🙂")
                    continue
                # Don't make Meta wait for Claude: queue the work, answer 200 now.
                background.add_task(process_and_send, msg["from"], msg["text"]["body"])
    return {"status": "received"}


class ChatIn(BaseModel):
    phone: str
    text: str


@app.post("/chat")
def chat(body: ChatIn):
    """Local testing without WhatsApp: same brain, reply returned directly."""
    return {"reply": handle_message(body.phone, body.text)}
