"""
LESSON 1 - Your first call to Claude
====================================
New idea: send ONE message, get ONE answer back.

Run:  python lessons/01_first_call.py
"""
import sys
from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")  # lets Windows print symbols like → and ²
load_dotenv()                             # loads ANTHROPIC_API_KEY from .env

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

response = client.messages.create(
    model=MODEL,
    max_tokens=1024,                      # upper limit on the answer's length
    system="You are a friendly AI tutor. Answer in under 120 words.",
    messages=[
        {"role": "user", "content": "What is linear regression?"},
    ],
)

# response.content is a LIST of blocks. Usually you want the "text" blocks.
# (There can be other block types too, e.g. "thinking" or "tool_use" - see lesson 4.)
for block in response.content:
    if block.type == "text":
        print(block.text)

print("\n" + "=" * 40)
print("Stop reason :", response.stop_reason)       # end_turn = finished normally
print("Input tokens:", response.usage.input_tokens)
print("Output tokens:", response.usage.output_tokens)

# TRY IT:
#  1. Change the question.
#  2. Change the system prompt to "Answer like a pirate." - see how much it steers Claude.
#  3. Set max_tokens=30 and watch stop_reason become "max_tokens".
