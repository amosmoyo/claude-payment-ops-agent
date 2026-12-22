"""
LESSON 3 - Streaming
====================
New idea: print the answer word-by-word as it is generated, instead of
waiting for the whole thing. This is how chat apps feel "live".

Run:  python lessons/03_streaming.py
"""
import sys
from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"

with client.messages.stream(
    model=MODEL,
    max_tokens=2048,
    messages=[{"role": "user", "content": "Explain gradient descent with a simple analogy."}],
) as stream:
    for text in stream.text_stream:       # each chunk arrives as soon as it's ready
        print(text, end="", flush=True)

    final = stream.get_final_message()    # the complete message, same shape as lesson 1

print("\n\n" + "=" * 40)
print("Output tokens:", final.usage.output_tokens)

# TRY IT:
#  Ask for something long ("Write a 500-word story") and compare the feel
#  with lesson 1, where you wait for everything before seeing anything.
