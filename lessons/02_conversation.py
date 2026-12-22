"""
LESSON 2 - A conversation (memory)
==================================
New idea: the API has NO memory. To "remember", you keep a list of every
message and send the WHOLE list each time.

Run:  python lessons/02_conversation.py      (type 'quit' to stop)
"""
import sys
from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

messages = []  # <- this list IS the memory

while True:
    user_text = input("\nYou: ")
    if user_text.strip().lower() in ("quit", "exit"):
        break

    # 1. Add what the user said
    messages.append({"role": "user", "content": user_text})

    # 2. Send the full history
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system="You are a friendly AI tutor. Keep answers short.",
        messages=messages,
    )

    # 3. Add Claude's reply to the history too.
    #    Append response.content as-is (all blocks), not just the text.
    messages.append({"role": "assistant", "content": response.content})

    reply = "".join(b.text for b in response.content if b.type == "text")
    print(f"\nClaude: {reply}")
    print(f"   [messages in history: {len(messages)}, input tokens: {response.usage.input_tokens}]")

# TRY IT:
#  1. Say "My name is Sam", then ask "What's my name?" - it remembers.
#  2. Watch "input tokens" grow every turn: you re-send the whole history each time.
#  3. Comment out step 3 and ask again - now it forgets everything.
