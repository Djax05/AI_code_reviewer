import sys
import asyncio
import json
from contextlib import AsyncExitStack

from anthropic import Anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv


load_dotenv(override=True)


# ============================================================
# SYSTEM PROMPT
# This is Claude's "job description" — it shapes all behavior
# ============================================================

SYSTEM_PROMPT = """You are an expert code reviewer. When given a GitHub PR to review:

1. First, fetch the PR details to understand what it's about
2. Then, get the diff to see the actual code changes
3. If any changes look suspicious or complex, fetch the full file for context
4. Finally, provide a thorough code review covering:
   - Bugs or logic errors
   - Security concerns
   - Code style and readability
   - Suggestions for improvement

Be specific — reference exact line numbers and filenames.
Be constructive — explain WHY something is an issue, not just WHAT.
"""


class CodeReviewAgent:
    def __init__(self):
        self.anthropic = Anthropic()

        self.session = None

        self.exit_stack = AsyncExitStack()

    async def connect_to_server(self):
        """
        Launch server.py as a subprocess and connect to it via MCP

        Analogy: Starting the kitchen (server.py) and opening
        the service window so the chef (Claude can send orders
        """

        server_params = StdioServerParameters(
            command=sys.executable,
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
        print(f"Connected! Available tools: {[t.name for t in response.tools]}")

    def get_tools_for_claude(self, mcp_tools):
        """
        Convert MCP tool schemas to Anthropic's format.

        WHY: MCP and Anthropic describe tools slightly differently.
        MCP uses: name, description, inputSchema
        Claude uses: name, description, input_schema (note the underscore!)

        Analogy: Translating a French recipe into English
        so the English-speaking chef can read it.
        """

        return [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.inputSchema,
            }
            for tool in mcp_tools
        ]

    async def review_pr(self, user_message: str) -> str:
        """
        The AGENTIC LOOP — the heart of the agent.

        1. Send user's message + tool list to Claude
        2. If Claude wants a tool → run it, feed result back
        3. Repeat until Claude gives a final answer

        Analogy: The chef keeps asking the kitchen for ingredients
        until they have everything they need to plate the dish.
        """

        tools_response = await self.session.list_tools()
        tools = self.get_tools_for_claude(tools_response.tools)

        messages = [{"role": "user", "content": user_message}]

        while True:
            response = self.anthropic.messages.create(
                model="claude-sonnet-4-6-20250514",
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                messages=messages,
                tools=tools,
            )

            if response.stop_reason == "end_turn":
                final_text = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        final_text += block.text
                return final_text

            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f" -> Calling tool: {block.name}")
                    print(f"    With input: {json.dumps(block.input, indent=2)}")

                    # Execute the tool via MCP (this calls server.py)
                    result = await self.session.call_tool(
                        block.name,       # e.g., "get_pull_request"
                        block.input       # e.g., {"owner": "...", "pr_number": 42}
                    )

                    # Package the result for Claude
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,     # Links result to the call
                        "content": result.content,    # The actual data from GitHub
                    })
            # Feed all tool results back to Claude as a "user" message
            messages.append({"role": "user", "content": tool_results})


async def main():
    """Entry point — connect to server and run a review."""
    agent = CodeReviewAgent()

    try:
        # Start the MCP server and connect
        await agent.connect_to_server()

        # Ask Claude to review a PR (change this to your repo!)
        review = await agent.review_pr(
            "Review PR #1 in the repo owner/repo-name"
        )
        print("\n" + "=" * 60)
        print("CODE REVIEW RESULT")
        print("=" * 60)
        print(review)

    finally:
        # Clean up all connections
        await agent.exit_stack.aclose()


# Run the async main function
if __name__ == "__main__":
    asyncio.run(main())
