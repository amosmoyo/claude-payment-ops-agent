"""
LESSON 5 - Your first agent (the agent loop)
============================================
New idea: an AGENT is just lesson 4 inside a loop.
Keep calling Claude and running the tools it asks for, until it says it's done.

    while True:
        ask Claude
        if Claude is done -> stop
        run every tool Claude asked for, send results back

Claude decides which tools to use, in what order, and how many times.
That decision-making is what makes it an "agent".

Run:  python lessons/05_agent_loop.py
"""
import sys
import json
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
NOTES_FILE = Path(__file__).parent / "notes.txt"


# ---------------- Tools (plain Python functions) ----------------
def calculate(a: float, b: float, operation: str) -> str:
    ops = {"add": a + b, "subtract": a - b, "multiply": a * b,
           "divide": a / b if b != 0 else "error: division by zero"}
    return str(ops.get(operation, f"error: unknown operation {operation}"))


def get_current_time() -> str:
    return datetime.now().strftime("%A %d %B %Y, %H:%M")


def save_note(text: str) -> str:
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(text + "\n")
    return f"Saved note to {NOTES_FILE.name}"


# Map tool names -> functions, so the loop can call them by name
TOOL_FUNCTIONS = {
    "calculate": calculate,
    "get_current_time": get_current_time,
    "save_note": save_note,
}

# ---------------- Tool descriptions for Claude ----------------
tools = [
    {
        "name": "calculate",
        "description": "Do basic arithmetic on two numbers.",
        "input_schema": {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
                "operation": {"type": "string", "enum": ["add", "subtract", "multiply", "divide"]},
            },
            "required": ["a", "b", "operation"],
        },
    },
    {
        "name": "get_current_time",
        "description": "Get the current local date and time.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "save_note",
        "description": "Save a line of text to the user's notes file.",
        "input_schema": {
            "type": "object",
            "properties": {"text": {"type": "string", "description": "The note to save"}},
            "required": ["text"],
        },
    },
]


# ---------------- The agent loop ----------------
def run_agent(task: str, max_steps: int = 10) -> str:
    messages = [{"role": "user", "content": task}]

    for step in range(1, max_steps + 1):          # safety limit so it can't loop forever
        response = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system="You are a helpful assistant. Use the tools whenever they help.",
            tools=tools,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": response.content})

        # Done? Return the final text.
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        # Otherwise run EVERY tool Claude asked for (it may ask for several at once)
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  [step {step}] {block.name}({json.dumps(block.input)})", end="")
                try:
                    result = TOOL_FUNCTIONS[block.name](**block.input)
                    is_error = False
                except Exception as e:                # report errors back - Claude can recover
                    result, is_error = f"Error: {e}", True
                print(f"  ->  {result}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                    "is_error": is_error,
                })

        # All results go back together in ONE user message
        messages.append({"role": "user", "content": tool_results})

    return "Stopped: reached max_steps."


if __name__ == "__main__":
    task = (
        "What's the time right now? Also, I earn 45,000 a month - what's that for a year, "
        "and what's 15% of the yearly amount? Save a note with the yearly total and the 15%."
    )
    print(f"TASK: {task}\n")
    answer = run_agent(task)
    print(f"\nFINAL ANSWER:\n{answer}")

# TRY IT:
#  1. Read the [step N] lines: Claude planned the steps itself.
#     Notice that step 2's input uses step 1's result - that's chaining.
#  2. Open lessons/notes.txt to see what the agent saved.
#  3. Add your own tool, e.g. read_notes() that returns the file's contents.
#     You need: the function, an entry in TOOL_FUNCTIONS, and a description in `tools`.
