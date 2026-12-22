import sys
import json
from pathlib import Path

from dotenv import load_dotenv

import anthropic

sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()

client = anthropic.Anthropic()

MODEL = "claude-sonnet-5-5"
token_limit = 200
system = "You are my AI tutor, give breif but correct answers"

HISTORY_FILE = Path(__file__).parent / "CHAT" / "chat_history.json"


def load_history():
    """Read past messages from the JSON file. Empty or missing file -> empty list."""
    if HISTORY_FILE.exists() and HISTORY_FILE.read_text(encoding="utf-8").strip():
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return []


def save_history(messages):
    """Write all messages to the JSON file (overwrites it)."""
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(messages, indent=2, ensure_ascii=False), encoding="utf-8")


message = load_history()
print(f"Loaded {len(message)} messages from {HISTORY_FILE.name}")

while True:
    user_text = input("\nYou ")

    if user_text.strip().lower() in ("quit", "exit"):
        break

    if not user_text.strip():   # empty input (just Enter or spaces) -> ask again
        continue

    message.append({"role": "user", "content": user_text})

    response = client.messages.create(
        model=MODEL, max_tokens=token_limit, system=system, messages=message
    )

    reply = ""

    for block in response.content:
        if block.type == "text":
            reply += block.text

    # Save Claude's reply in the history too - without this Claude has no memory
    if reply:
        message.append({"role": "assistant", "content": reply})
    else:
        message.pop()  # no text came back: drop the unanswered question so history stays valid

    save_history(message)

    print(f"Claude {reply}")
    print(f"[message in history {len(message)},  Token usage {response.usage.input_tokens}, {response.usage.output_tokens}]")
