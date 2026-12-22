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
    
    print("Claude ", end="", flush=True)
    
    reply = ""
    
    with client.messages.stream(model=MODEL,max_tokens=token_limit,system=system,messages=message, output_config={"effort":"low"}) as stream:
        
        for text in stream.text_stream:
            print(text, end="", flush=True)
            reply += text
            
        response = stream.get_final_message()
        
    print()   

    # Save Claude's reply in the history too - without this Claude has no memory
    if reply:
        message.append({"role": "assistant", "content": reply})
    else:
        message.pop()  # no text came back: drop the unanswered question so history stays valid

    save_history(message)

    print(f"[message in history {len(message)},  Token usage {response.usage.input_tokens}, {response.usage.output_tokens}]")
