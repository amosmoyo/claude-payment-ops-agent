"""
STEP 4b - MCP CLIENT AGENT: an agent that DISCOVERS its tools
=============================================================
Compare with tooluse_beta.py: there the tools were Python functions inside the
agent's own file. Here the agent contains NO tool code at all. It:
  1. starts the MCP server (step4_mcp_server.py) as a separate process
  2. asks it "what tools do you have?"         (list_tools)
  3. converts them into Claude tools           (async_mcp_tool)
  4. runs the normal Tool Runner loop - each tool call travels to the server and back

Add a tool to the server and this agent picks it up with zero code changes.

Run:  python roadmap/step4_mcp_agent.py
"""
import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from anthropic import AsyncAnthropic
from anthropic.lib.tools.mcp import async_mcp_tool   # MCP tool -> Claude tool converter
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

MODEL = "claude-sonnet-5-5"
SERVER_SCRIPT = Path(__file__).parent / "step4_mcp_server.py"

SYSTEM_PROMPT = (
    "You are a Tier-2 Payment Operations Assistant. For any transaction reference, "
    "check BOTH the switch and the core ledger, then say in 2-3 sentences whether the "
    "two systems agree and what a human should do. State facts only from tool results."
)


async def main():
    client = AsyncAnthropic()   # async client, because the MCP connection is async

    # How to START the server: run it with the same Python interpreter as this script.
    server = StdioServerParameters(command=sys.executable, args=[str(SERVER_SCRIPT)])

    # stdio_client starts the server process and gives us its read/write streams.
    # ClientSession speaks the MCP protocol over them. Both close cleanly on exit.
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()                  # MCP handshake

            # ---- DISCOVERY: the agent learns its tools from the server ----
            listed = await session.list_tools()
            print("Tools discovered from the MCP server:")
            for t in listed.tools:
                print(f"  - {t.name}: {t.description.splitlines()[0]}")

            # Each MCP tool becomes a runnable tool. When Claude calls it, the
            # helper forwards the call to the server via `session`.
            tools = [async_mcp_tool(t, session) for t in listed.tools]

            print("\nType a question (e.g. 'TXN1004 customer complaint'), or 'exit'.")
            while True:
                # input() blocks, so run it in a thread to keep the async loop healthy.
                try:
                    question = (await asyncio.to_thread(input, "\nOps User > ")).strip()
                except (EOFError, KeyboardInterrupt):
                    break
                if not question:
                    continue
                if question.lower() in {"exit", "quit"}:
                    break

                # Same Tool Runner as tooluse_beta.py - it doesn't care that the
                # tools live in another process.
                runner = client.beta.messages.tool_runner(
                    model=MODEL,
                    max_tokens=2048,
                    system=SYSTEM_PROMPT,
                    tools=tools,
                    messages=[{"role": "user", "content": question}],
                    max_iterations=6,
                )
                final = None
                async for message in runner:
                    for block in message.content:
                        if block.type == "tool_use":
                            print(f"  [via MCP] {block.name}({block.input})")
                    final = message
                answer = "".join(b.text for b in final.content if b.type == "text")
                print(f"\nAgent > {answer}")


if __name__ == "__main__":
    asyncio.run(main())
