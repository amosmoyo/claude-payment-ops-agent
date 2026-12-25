"""
Gap 5 - REFLECTION LOOP (check -> fix, at most 2 rounds)
========================================================
Reflection = the agent checks its own output and improves it before anyone sees it.

The guide's rules, all followed here:
  1. OBJECTIVE CHECKS FIRST - plain code, no model: is every price real? is it short
     enough for WhatsApp? does it use WhatsApp formatting?
  2. Tell the model the CONCRETE problems ("KES 6,000 is not a real price"),
     never a vague "make it better".
  3. STOP RULE: at most 2 revision rounds. If it still fails, don't send it - hand over.

    draft = agent.run(task)
    for round in range(2):
        problems = check(draft)
        if not problems: break
        draft = agent.run(task + "Fix these problems: " + problems)

Demo: we plant a BAD first draft (wrong price + markdown, the kind of mistake a real bot
makes) so you can watch the loop catch and fix it.

Run:  python advanced/04_reflection.py
"""
import re

from common import MODEL  # noqa: F401  (rag_demo.answer uses the same model)
from rag_demo import answer
from shop_data import KNOWLEDGE, PRODUCTS

MAX_ROUNDS = 2
MAX_CHARS = 600   # WhatsApp replies should be short

# Every KES amount that really exists in the shop data (prices, fees, instalments...)
BASE_AMOUNTS = {p["price_kes"] for p in PRODUCTS.values()}
for chunk in KNOWLEDGE:
    BASE_AMOUNTS |= {int(n.replace(",", "")) for n in re.findall(r"KES ([\d,]+)", chunk["text"])}

# LESSON FROM THE FIRST RUN: the checker only knew single prices, so it rejected the
# bot's CORRECT total "KES 40,500" (8,500 + 32,000) twice, and the stop rule escalated a
# good answer. Checks can be wrong too - test your checks like you test your agent.
# SECOND LESSON: my first fix allowed sums of ANY amounts (fees too), which made almost
# every number "valid" - the check stopped catching the wrong KES 28,000. Too strict blocks
# good answers; too loose lets bad ones through.
# Exact rule: single amounts, or totals of up to 3 PRODUCT prices only.
PRODUCT_PRICES = [p["price_kes"] for p in PRODUCTS.values()] + [0]
REAL_AMOUNTS = BASE_AMOUNTS | ({a + b + c for a in PRODUCT_PRICES for b in PRODUCT_PRICES
                                for c in PRODUCT_PRICES} - {0})


def _test_checker() -> None:
    """Test the CHECK itself, with known answers, before trusting it on the bot."""
    assert check("Total: KES 40,500") == [], "real total (8,500 + 32,000) must pass"
    assert check("Battery: KES 28,000"), "wrong price must fail"
    assert check("Total: KES 36,500"), "wrong total must fail"
    assert check("**bold**"), "markdown must fail"
    print("checker self-test: ✅ passes real totals, ✅ catches wrong prices and markdown\n")


def check(reply: str) -> list[str]:
    """OBJECTIVE checks in code. Returns a list of concrete problems (empty = pass)."""
    problems = []
    for amount in re.findall(r"KES\s?([\d,]+)", reply):
        if int(amount.replace(",", "")) not in REAL_AMOUNTS:
            problems.append(f"'KES {amount}' is not a real price or fee in our data. Look it up again.")
    if len(reply) > MAX_CHARS:
        problems.append(f"Too long for WhatsApp ({len(reply)} characters, max {MAX_CHARS}).")
    if "**" in reply or re.search(r"^#", reply, re.M):
        problems.append("Uses ** or # markdown. WhatsApp needs *single asterisks* and no headings.")
    return problems


def reflect(question: str, draft: str) -> str | None:
    """Check the draft; revise up to MAX_ROUNDS times. Returns a passing reply, or None."""
    for round_no in range(1, MAX_ROUNDS + 1):
        problems = check(draft)
        if not problems:
            print(f"  ✅ round {round_no}: passes all checks")
            return draft
        print(f"  ❌ round {round_no}: {len(problems)} problem(s)")
        for p in problems:
            print(f"     - {p}")
        # Revise: same agent (with its tools), told exactly what's wrong.
        draft, _, _ = answer(
            f"Customer question: {question}\n\nYour draft reply was:\n{draft}\n\n"
            f"Fix these problems and write the corrected reply only:\n- " + "\n- ".join(problems),
            verbose=False,
        )
        print(f"  ✏️  revised: {draft.replace(chr(10), ' ')}")

    # Stop rule reached: one last check, then give up rather than send something wrong.
    if not check(draft):
        print("  ✅ final check passes")
        return draft
    print("  ⛔ still failing after 2 rounds - hand over to a human instead of sending")
    return None


if __name__ == "__main__":
    _test_checker()
    question ="How much is the 100W panel and the 100Ah battery together?"

    # A planted bad draft: wrong battery price (real one is KES 32,000) and markdown.
    bad_draft = ("## Prices\n**100W panel:** KES 8,500\n**100Ah battery:** KES 28,000\n"
                 "**Total:** KES 36,500")
    print(f"👤 {question}\n📝 first draft: {bad_draft.replace(chr(10), ' | ')}\n")

    final = reflect(question, bad_draft)
    print(f"\n📤 sent to customer: {final if final else '(nothing - escalated to a human)'}")
