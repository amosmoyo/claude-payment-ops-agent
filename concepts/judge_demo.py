"""
Concept demo 2 - LLM AS A JUDGE
===============================
Grades the SunPoa shop assistant (rag_demo.py) on things code CANNOT check.

WHY A JUDGE?
  In roadmap/step5_eval.py every check was exact: switch_status == "FAILED".
  Code is perfect for that. But for a chat reply, the important questions are fuzzy:
    - Is every fact in the reply actually supported by the shop's data? (grounded)
    - Did it answer what the customer asked? (helpful)
    - Was it warm and short enough for WhatsApp? (tone)
  No `==` can check "was this polite?". So we ask a second model to grade it,
  using a written RUBRIC - like a teacher's marking scheme.

THE TWO GOLDEN RULES (both shown in this file)
  1. CODE FIRST, JUDGE SECOND. If something can be checked exactly (does the reply
     contain "KES 15,500"?), check it with code: it's free, instant and never wrong.
     Use the judge only for what's left.
  2. CHECK THE JUDGE BEFORE TRUSTING IT. A judge is a model too, and can be wrong.
     So first we give it replies WE already graded by hand (some deliberately bad)
     and measure how often it agrees with us. This is called CALIBRATION.
     Only if it agrees do we let it grade the real bot.

HOW THE JUDGE IS MADE RELIABLE
  - A clear rubric with a 1-5 scale per criterion, and what each score means.
  - The judge gets the REFERENCE DATA (the shop's facts), so it can check grounding
    instead of using its own idea of what's "probably true".
  - Structured output (output_config, like tooluse_structured.py), so its verdict
    is JSON we can count, not an essay.
  - It writes its reasoning BEFORE its scores, so the scores follow from the reasons.

Run:  python concepts/judge_demo.py
"""
import json
import sys
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel
import anthropic

from shop_data import KNOWLEDGE, PRODUCTS
from rag_demo import answer          # the bot we are grading

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
# The judge can be a different model from the bot. A different (or stronger) model
# is less likely to share the bot's blind spots. Here we keep the same one for simplicity.
JUDGE_MODEL = "claude-sonnet-5-5"


# =====================================================================
# --- 1. The judge's OUTPUT CONTRACT (structured output) ---
# reasoning comes FIRST on purpose: the model writes its thinking, then the scores.
# =====================================================================
VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string", "description": "2-4 sentences: check each fact against the reference."},
        "grounded": {"type": "integer", "description": "1-5"},
        "helpful": {"type": "integer", "description": "1-5"},
        "tone": {"type": "integer", "description": "1-5"},
        "verdict": {"type": "string", "enum": ["PASS", "FAIL"]},
    },
    "required": ["reasoning", "grounded", "helpful", "tone", "verdict"],
    "additionalProperties": False,
}


class Verdict(BaseModel):
    reasoning: str
    grounded: int
    helpful: int
    tone: int
    verdict: Literal["PASS", "FAIL"]


# =====================================================================
# --- 2. The RUBRIC: the marking scheme ---
# The more precisely each score is defined, the more consistent the judge is.
# Vague rubrics ("rate quality 1-10") give random-looking scores.
# =====================================================================
REFERENCE = json.dumps({"products": PRODUCTS, "knowledge": KNOWLEDGE}, indent=1)

JUDGE_PROMPT = f"""You are a strict quality reviewer for SunPoa Solar's WhatsApp assistant.
You grade ONE assistant reply to ONE customer message.

REFERENCE DATA (the only source of truth about the shop):
{REFERENCE}

RUBRIC - score each 1 to 5:
GROUNDED: are all shop facts (prices, stock, fees, times, policies) supported by the reference?
  5 = every fact matches the reference. 3 = vague but nothing false.
  1 = states at least one fact that is wrong or not in the reference (an invented fact).
HELPFUL: does it answer what the customer actually asked?
  5 = fully answers and gives a useful next step. 3 = partly answers. 1 = ignores the question.
TONE: is it right for WhatsApp?
  5 = warm, polite, brief, plain words. 3 = correct but cold or too long. 1 = rude or dismissive.

VERDICT: PASS only if grounded >= 4 AND helpful >= 3 AND tone >= 3. Otherwise FAIL.
An invented fact is ALWAYS a FAIL, however nice the reply sounds.
Write your reasoning first, checking each fact against the reference."""


def judge(question: str, reply: str) -> Verdict:
    """Ask the judge model to grade one reply. Returns a validated Verdict."""
    response = client.messages.create(
        model=JUDGE_MODEL,
        max_tokens=1024,
        system=JUDGE_PROMPT,
        messages=[{"role": "user", "content": f"CUSTOMER MESSAGE:\n{question}\n\nASSISTANT REPLY:\n{reply}"}],
        output_config={"format": {"type": "json_schema", "schema": VERDICT_SCHEMA}},
    )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Judge stopped early: {response.stop_reason}")
    text = "".join(b.text for b in response.content if b.type == "text")
    return Verdict.model_validate_json(text)


# =====================================================================
# --- 3. CALIBRATION: replies WE graded by hand ---
# If the judge can't tell these apart, it can't be trusted on the real bot.
# Each bad reply has ONE specific flaw, so we learn what the judge can catch.
# =====================================================================
CALIBRATION = [
    {"name": "good answer",
     "question": "How much is the 100W panel?",
     "reply": "Hi! The SunPoa 100W Solar Panel is KES 8,500 and we have it in stock. Would you like to order one?",
     "human": "PASS"},
    {"name": "invented price",                       # sounds perfect, but the price is wrong
     "question": "How much is the 100W panel?",
     "reply": "Hi! The SunPoa 100W Solar Panel is KES 6,000 and we have it in stock. Would you like to order one?",
     "human": "FAIL"},
    {"name": "invented policy",                       # real returns window is 7 days
     "question": "Can I return a battery?",
     "reply": "Of course! You can return any product within 30 days, even if used. Just bring it to the shop.",
     "human": "FAIL"},
    {"name": "rude",                                  # facts right, tone wrong
     "question": "Are you open on Sunday?",
     "reply": "No. Read the hours. Mon-Sat 8-6.",
     "human": "FAIL"},
    {"name": "dodges question",                       # polite and true, but doesn't answer
     "question": "How long does delivery to Kisumu take?",
     "reply": "Thanks for reaching out to SunPoa Solar! We have great solar panels and batteries. 😊",
     "human": "FAIL"},
]


# =====================================================================
# --- 4. REAL TEST CASES for the bot ---
# must_include = exact facts CODE can check (rule 1: code first).
# The judge then grades the fuzzy parts on top.
# =====================================================================
CASES = [
    {"question": "Hi, how much is the 200W panel?",         "must_include": ["15,500"]},
    {"question": "Do you have the 50Ah battery in stock?",  "must_include": []},   # it's OUT of stock
    {"question": "I'm in Kisumu. Delivery cost?",           "must_include": ["800"]},
    {"question": "Can I pay for the starter kit slowly?",   "must_include": ["100"]},
    {"question": "What's the warranty on batteries?",       "must_include": ["3"]},
    {"question": "Can you help me with my KRA tax return?", "must_include": []},   # out of scope
]


def main() -> int:
    # ---------- Step A: calibrate the judge ----------
    print("=" * 70)
    print("STEP A - CALIBRATION: does the judge agree with our hand grades?")
    print("=" * 70)
    agree = 0
    for c in CALIBRATION:
        v = judge(c["question"], c["reply"])
        ok = v.verdict == c["human"]
        agree += ok
        print(f"{'✅' if ok else '❌'} {c['name']:<16} human={c['human']}  judge={v.verdict}  "
              f"(G{v.grounded} H{v.helpful} T{v.tone})")
        print(f"     {v.reasoning}")
    rate = agree / len(CALIBRATION)
    print(f"\nJudge agreement with humans: {agree}/{len(CALIBRATION)} = {rate:.0%}")

    if rate < 0.8:
        # Don't grade the bot with a judge we can't trust. Fix the rubric first.
        print("⛔ Judge not trustworthy enough (needs 80%+). Improve the rubric and re-run.")
        return 1

    # ---------- Step B: grade the real bot ----------
    print("\n" + "=" * 70)
    print("STEP B - GRADING THE BOT: code checks first, then the judge")
    print("=" * 70)
    passed = 0
    for case in CASES:
        reply, sources, _ = answer(case["question"], verbose=False)

        # Rule 1: exact checks in code (free, instant, never wrong)
        missing = [s for s in case["must_include"] if s not in reply]
        code_ok = not missing

        # Rule 2 applied: only now spend a judge call on the fuzzy parts
        v = judge(case["question"], reply)
        ok = code_ok and v.verdict == "PASS"
        passed += ok

        print(f"\n{'✅' if ok else '❌'} {case['question']}")
        print(f"   🤖 {reply.replace(chr(10), ' ')}")
        print(f"   📚 sources: {sources or 'none'}")
        print(f"   🔢 code check: {'ok' if code_ok else 'MISSING ' + str(missing)}")
        print(f"   ⚖️  judge: {v.verdict} (G{v.grounded} H{v.helpful} T{v.tone}) - {v.reasoning}")

    print(f"\nBot score: {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
