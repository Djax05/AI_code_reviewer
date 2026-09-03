# ============================================================
# test_agent_free.py — Test the ENTIRE agent without API credits
# ============================================================
#
# WHAT'S REAL:  MCP connection, server.py, GitHub API calls, the loop
# WHAT'S FAKE:  Only Claude's brain (scripted responses instead)
#
# ANALOGY: Rehearsing a movie scene with a stunt double.
# Same set, same cameras — just no expensive star.
#
# HOW TO RUN:
# 1. Edit OWNER, REPO, PR_NUMBER below (a real PR you can access)
# 2. uv run python test_agent_free.py
# ============================================================

import asyncio
import sys                              # For sys.executable (venv Python)
from types import SimpleNamespace       # Quick way to build fake objects
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv

load_dotenv(override=True)

# ╔══════════════════════════════════════════════════╗
# ║  EDIT THESE — point to a real PR you can access  ║
# ╚══════════════════════════════════════════════════╝
OWNER = "Djax05"
REPO = "Sentiment-Analysis"
PR_NUMBER = 1


# ── THE STUNT DOUBLE ────────────────────────────────────────
# A fake Claude that follows a fixed script instead of thinking

class MockClaude:
    """
    Mimics anthropic_client.messages.create() with scripted responses.

    Script:
      Call 1 → "I want to call get_pull_request"
      Call 2 → "I want to call get_pr_diff"
      Call 3 → "Here's my review, I'm done" (end_turn)
    """

    def __init__(self):
        self.call_count = 0   # Tracks which step of the script we're on

    def create(self, **kwargs):
        """Fake version of messages.create() — ignores most inputs."""
        self.call_count += 1

        if self.call_count == 1:
            # SCRIPT STEP 1: ask for PR details
            # SimpleNamespace = quick fake object with attributes
            return SimpleNamespace(
                stop_reason="tool_use",
                content=[
                    SimpleNamespace(
                        type="tool_use",
                        id="fake_call_001",          # Fake but unique ID
                        name="get_pull_request",
                        input={
                            "repo": f"{OWNER}/{REPO}",   # ✅ single "owner/repo" string
                            "pr_number": PR_NUMBER,
                        },
                    )
                ],
            )

        elif self.call_count == 2:
            # SCRIPT STEP 2: ask for the diff
            return SimpleNamespace(
                stop_reason="tool_use",
                content=[
                    SimpleNamespace(
                        type="tool_use",
                        id="fake_call_002",
                        name="get_pr_diff",
                        input={
                                "repo": f"{OWNER}/{REPO}",   # ✅ single "owner/repo" string
                                "pr_number": PR_NUMBER,
                            },
                    )
                ],
            )

        else:
            # SCRIPT STEP 3: pretend to write a review, then stop
            return SimpleNamespace(
                stop_reason="end_turn",
                content=[
                    SimpleNamespace(
                        type="text",
                        text=(
                            "## [MOCK REVIEW]\n"
                            "This is a scripted response — no API was called.\n"
                            "If you can read this, your ENTIRE pipeline works:\n"
                            "MCP connection ✅  Tools ✅  GitHub ✅  Loop ✅\n"
                            "Add credits and swap in the real Claude to go live!"
                        ),
                    )
                ],
            )


# Wrapper so mock_client.messages.create(...) works like the real SDK
class MockAnthropicClient:
    def __init__(self):
        self.messages = MockClaude()


# ── THE AGENT (same structure as agents.py) ────────────────

class TestAgent:
    def __init__(self):
        # ⭐ THE ONLY DIFFERENCE from agents.py:
        # MockAnthropicClient() instead of Anthropic()
        self.anthropic = MockAnthropicClient()
        self.session = None
        self.exit_stack = AsyncExitStack()

    async def connect_to_server(self):
        """Launch server.py — this part is 100% REAL."""
        server_params = StdioServerParameters(
            command=sys.executable,   # Use the venv's Python
            args=["server.py"],
        )
        transport = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        read_stream, write_stream = transport
        self.session = await self.exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await self.session.initialize()

        response = await self.session.list_tools()
        print(f"✅ Connected! Tools: {[t.name for t in response.tools]}")

    async def review_pr(self, user_message: str) -> str:
        """The SAME agentic loop as agents.py — testing the real logic."""
        messages = [{"role": "user", "content": user_message}]

        while True:
            # Calls the MOCK instead of the real API (free!)
            response = self.anthropic.messages.create(
                messages=messages,
            )

            if response.stop_reason == "end_turn":
                # Mock says it's done — extract the text
                final_text = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        final_text += block.text
                return final_text

            # Mock wants a tool — run it FOR REAL via MCP
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"\n🔧 REAL tool call: {block.name}")
                    print(f"   Input: {block.input}")

                    # This ACTUALLY calls server.py → GitHub API
                    result = await self.session.call_tool(
                        block.name,
                        block.input,
                    )

                    # Show a preview of what GitHub returned
                    preview = str(result.content)[:200]
                    print(f"   ✅ GitHub returned: {preview}...")

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result.content,
                    })

            messages.append({"role": "user", "content": tool_results})


# ── RUN THE TEST ────────────────────────────────────────────

async def main():
    print("=" * 55)
    print("FREE TEST MODE — Claude is mocked, everything else real")
    print("=" * 55)

    agent = TestAgent()
    try:
        await agent.connect_to_server()
        result = await agent.review_pr(
            f"Review PR #{PR_NUMBER} in {OWNER}/{REPO}"
        )
        print("\n" + "=" * 55)
        print("FINAL OUTPUT")
        print("=" * 55)
        print(result)
    finally:
        await agent.exit_stack.aclose()


if __name__ == "__main__":
    asyncio.run(main())