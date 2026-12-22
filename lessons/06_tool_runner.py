"""
LESSON 6 - The same agent, with less code (Tool Runner)
=======================================================
New idea: the SDK can write the loop from lesson 5 for you.

- @beta_tool turns a normal function into a tool. The description and input
  schema are generated from the type hints and the docstring.
- client.beta.messages.tool_runner(...) runs the "ask -> run tools -> repeat" loop.

Do lesson 5 first so you know what this is doing for you behind the scenes.

Run:  python lessons/06_tool_runner.py
"""
import sys
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import anthropic
from anthropic import beta_tool

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
NOTES_FILE = Path(__file__).parent / "notes.txt"


@beta_tool
def calculate(a: float, b: float, operation: str) -> str:
    """Do basic arithmetic on two numbers.

    Args:
        a: First number.
        b: Second number.
        operation: One of add, subtract, multiply, divide.
    """
    print(f"  [tool] calculate({a}, {b}, {operation})")
    ops = {"add": a + b, "subtract": a - b, "multiply": a * b,
           "divide": a / b if b != 0 else "error: division by zero"}
    return str(ops.get(operation, f"error: unknown operation {operation}"))


@beta_tool
def get_current_time() -> str:
    """Get the current local date and time."""
    print("  [tool] get_current_time()")
    return datetime.now().strftime("%A %d %B %Y, %H:%M")


@beta_tool
def read_notes() -> str:
    """Read everything in the user's notes file."""
    print("  [tool] read_notes()")
    return NOTES_FILE.read_text(encoding="utf-8") if NOTES_FILE.exists() else "(no notes yet)"


runner = client.beta.messages.tool_runner(
    model=MODEL,
    max_tokens=2048,
    tools=[calculate, get_current_time, read_notes],
    messages=[{
        "role": "user",
        "content": "Read my notes. If there's a yearly salary in there, tell me what it is per week (52 weeks).",
    }],
)

final = runner.until_done()      # runs the whole loop and returns the last message
print("\nFINAL ANSWER:\n" + "".join(b.text for b in final.content if b.type == "text"))

# TRY IT:
#  Compare this file with lesson 5: same behaviour, roughly half the code.
#  Use the manual loop when you want full control; use the runner otherwise.
