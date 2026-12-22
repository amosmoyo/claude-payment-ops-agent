"""
LESSON 4b - Three more tools
============================
Same pattern as lesson 4, with three different kinds of tool:

  1. convert_currency  - a CALCULATOR tool   (works something out)
  2. lookup_student    - a DATA LOOKUP tool  (reads from a "database")
  3. add_todo          - an ACTION tool      (changes something: writes to a file)

Each question below needs a different tool. Claude picks which one.

Run:  python lessons/04b_three_tools.py
"""
import sys
from pathlib import Path
from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"


# ============ 1. CALCULATOR TOOL: convert currency (fake rates) ============
RATES_TO_USD = {"USD": 1.0, "KES": 0.0077, "EUR": 1.08, "GBP": 1.27, "ZAR": 0.055}

def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    f, t = from_currency.upper(), to_currency.upper()
    if f not in RATES_TO_USD or t not in RATES_TO_USD:
        return f"Error: supported currencies are {', '.join(RATES_TO_USD)}"
    result = amount * RATES_TO_USD[f] / RATES_TO_USD[t]
    return f"{amount:,.2f} {f} = {result:,.2f} {t}"


# ============ 2. DATA LOOKUP TOOL: find a student (fake database) ============
STUDENTS = {
    "S001": {"name": "Grace", "course": "Data Science", "grade": 87},
    "S002": {"name": "Brian", "course": "AI Engineering", "grade": 74},
    "S003": {"name": "Aisha", "course": "AI Engineering", "grade": 92},
}

def lookup_student(name: str) -> str:
    for sid, s in STUDENTS.items():
        if s["name"].lower() == name.lower():
            return f"{sid}: {s['name']}, course={s['course']}, grade={s['grade']}"
    return f"No student named {name}"


# ============ 3. ACTION TOOL: add to a to-do list (writes a file) ============
TODO_FILE = Path(__file__).parent / "todo.txt"

def add_todo(task: str, priority: str = "normal") -> str:
    with open(TODO_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{priority}] {task}\n")
    return f"Added to {TODO_FILE.name}: [{priority}] {task}"


# ============ Descriptions Claude reads ============
tools = [
    {
        "name": "convert_currency",
        "description": "Convert money from one currency to another. Supported: USD, KES, EUR, GBP, ZAR.",
        "input_schema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number", "description": "How much money"},
                "from_currency": {"type": "string", "description": "Currency code, e.g. KES"},
                "to_currency": {"type": "string", "description": "Currency code, e.g. USD"},
            },
            "required": ["amount", "from_currency", "to_currency"],
        },
    },
    {
        "name": "lookup_student",
        "description": "Look up a student's course and grade by their first name.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Student's first name"}},
            "required": ["name"],
        },
    },
    {
        "name": "add_todo",
        "description": "Add a task to the user's to-do list.",
        "input_schema": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "What needs doing"},
                "priority": {"type": "string", "enum": ["low", "normal", "high"]},
            },
            "required": ["task"],
        },
    },
]

TOOL_FUNCTIONS = {
    "convert_currency": convert_currency,
    "lookup_student": lookup_student,
    "add_todo": add_todo,
}


def ask(question: str) -> None:
    """Lesson 4's round trip, for any of the tools above."""
    print(f"\nQUESTION: {question}")
    messages = [{"role": "user", "content": question}]

    response = client.messages.create(model=MODEL, max_tokens=1024, tools=tools, messages=messages)

    if response.stop_reason == "tool_use":
        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = TOOL_FUNCTIONS[block.name](**block.input)
                print(f"  tool used: {block.name}({block.input})  ->  {result}")
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})
        messages.append({"role": "user", "content": tool_results})
        response = client.messages.create(model=MODEL, max_tokens=1024, tools=tools, messages=messages)

    print("CLAUDE:", "".join(b.text for b in response.content if b.type == "text"))


ask("How much is 5,000 Kenyan shillings in US dollars?")
ask("What grade did Aisha get, and which course is she in?")
ask("Remind me to revise vectors tomorrow - it's important.")

# TRY IT:
#  1. Ask "Who is doing better, Grace or Brian?" - Claude calls lookup_student TWICE.
#  2. Ask to convert to JPY (not supported) - Claude reads the error and explains it.
#  3. Write your own 4th tool. Ideas: word_count(text), days_until(date), get_exchange_news().
