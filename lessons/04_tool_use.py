"""
LESSON 4 - Tool use (the key idea behind agents)
================================================
New idea: you describe a Python function to Claude. Claude can't run it -
instead it ASKS you to run it, you run it, and you send back the result.

The round trip:
   you  -> Claude : question + list of tools
   Claude -> you  : "please call get_weather(city='Nairobi')"   (stop_reason = "tool_use")
   you  -> Claude : the function's result
   Claude -> you  : final answer using that result               (stop_reason = "end_turn")

Run:  python lessons/04_tool_use.py
"""
import sys
from dotenv import load_dotenv
import anthropic

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"


# --- 1. A normal Python function (fake data, to keep it simple) ---
def get_weather(city: str) -> str:
    fake_data = {"nairobi": "24°C, partly cloudy", "london": "9°C, rain", "tokyo": "15°C, clear"}
    return fake_data.get(city.lower(), f"No weather data for {city}")


# --- 2. Describe it to Claude: name, what it does, what inputs it takes (JSON Schema) ---
tools = [
    {
        "name": "get_weather",
        "description": "Get the current weather for a city.",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name, e.g. Nairobi"},
            },
            "required": ["city"],
        },
    }
]

messages = [{"role": "user", "content": "Should I carry an umbrella in Nairobi today?"}]

# --- 3. First call: Claude decides whether it needs the tool ---
response = client.messages.create(model=MODEL, max_tokens=1024, tools=tools, messages=messages)
print("Stop reason after call 1:", response.stop_reason)   # -> "tool_use"

# --- 4. Find Claude's tool request and run the real function ---
messages.append({"role": "assistant", "content": response.content})

tool_results = []
for block in response.content:
    if block.type == "tool_use":
        print(f"Claude asked to run: {block.name}({block.input})")
        result = get_weather(**block.input)
        print(f"We ran it, result:   {result}")
        tool_results.append({
            "type": "tool_result",
            "tool_use_id": block.id,     # links this result to Claude's request
            "content": result,
        })

# Tool results go back in a "user" message
messages.append({"role": "user", "content": tool_results})

# --- 5. Second call: Claude uses the result to answer ---
response = client.messages.create(model=MODEL, max_tokens=1024, tools=tools, messages=messages)
print("Stop reason after call 2:", response.stop_reason)   # -> "end_turn"

print("\nClaude:", "".join(b.text for b in response.content if b.type == "text"))

# TRY IT:
#  1. Ask about London, then about Paris (not in fake_data) - see how Claude handles it.
#  2. Ask "What is 2+2?" - Claude won't use the tool, stop_reason is "end_turn" right away.
#     (This script assumes a tool call; lesson 5 handles both cases properly.)
