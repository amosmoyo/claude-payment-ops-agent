"""
STEP 4a - MCP SERVER: your payment tools as a reusable service
==============================================================
MCP (Model Context Protocol) is a standard plug between AI apps and tools.
Before MCP: every agent re-defined every tool (N apps x M tools = N*M integrations).
With MCP:   tools are written ONCE in a server; any MCP client can use them
            (your agent, Claude Desktop, Claude Code, ...)  ->  N + M.

What changed compared to step 2:
  - No hand-written JSON schemas. @mcp.tool() builds them from the type hints
    and docstrings, like @beta_tool did in tooluse_beta.py.
  - The tools live in their OWN process. The agent talks to it over stdin/stdout.

LEAST PRIVILEGE: this server exposes the READ tools only. reverse_transaction is
deliberately NOT here - a server that can't move money can't be tricked into it.
A separate, tightly controlled server would own write actions.

You don't run this file directly - step4_mcp_agent.py starts it for you.
(To try it with Claude Code:  claude mcp add payment-tools -- python roadmap/step4_mcp_server.py)

Uses mcp 2.x: `MCPServer` (it was called `FastMCP` in mcp 1.x).
"""
import logging

from mcp.server.mcpserver import MCPServer

import payment_systems as bank

# IMPORTANT: with the stdio transport, STDOUT *is* the protocol channel.
# A stray print() would corrupt the messages. Log to STDERR instead (logging's default).
logging.basicConfig(level=logging.WARNING)

# The name clients see. `instructions` is sent to clients as guidance for the model.
mcp = MCPServer(
    "payment-tools",
    instructions="Read-only access to the payment switch and core banking ledger.",
    log_level="WARNING",
)


@mcp.tool()
def check_switch_status(tx_ref: str) -> str:
    """Check the real-time status of a transaction on the external payment switch or mobile money rail.

    Args:
        tx_ref: Transaction reference ID, e.g. TXN1001
    """
    # Reuse the shared bank code: same validation, same data, same errors.
    # An exception here is sent back to the client as a tool error automatically.
    return bank.check_switch_status(tx_ref)


@mcp.tool()
def check_core_ledger(tx_ref: str) -> str:
    """Check whether a transaction has been posted or reversed in the core banking ledger.

    Args:
        tx_ref: Transaction reference ID, e.g. TXN1001
    """
    return bank.check_core_ledger(tx_ref)


if __name__ == "__main__":
    # "stdio" = talk over stdin/stdout. The client starts this process and owns it.
    # Other transports ("streamable-http") let many clients share one server over a network.
    mcp.run("stdio")
