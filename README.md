# AI Code Reviewer

An MCP server and Claude-powered agent that reviews GitHub pull requests. Point it at a PR and it fetches the diff, reads the description for context, pulls in surrounding file content when needed, and writes a code review — optionally posting it back to GitHub as a comment.

## How it works

**server.py** is an MCP (Model Context Protocol) server built with `FastMCP`. It wraps the GitHub API (via PyGithub) and exposes four tools: fetching PR metadata, fetching the PR diff, fetching the full content of a file, and posting a review comment back to the PR.

**agents.py** is the client. It launches `server.py` as a subprocess, connects to it over MCP (stdio), and runs the agentic loop: send Claude the user's request plus the list of available tools, let Claude decide which tool to call, execute that tool against the real GitHub API, feed the result back to Claude, and repeat until Claude has enough context to produce a final review instead of another tool call.

**Claude** is the reviewer. It decides, turn by turn, which tool it needs next — get the PR summary first, then the diff, then (if a change looks suspicious or needs more context) the full surrounding file — and writes the actual review once it has what it needs.

This request → tool call → tool result → request cycle is the **agentic loop**: instead of a single one-shot prompt, Claude drives a short conversation with itself, calling tools as needed, until it decides it's done (`stop_reason == "end_turn"`).

## Features

- **Understand a PR's intent** — fetches title, description, author, state, branch, and changed file list before looking at any code.
- **Review the actual diff** — pulls the full added/removed line diff across every changed file in the PR.
- **Pull extra context on demand** — if a diff alone isn't enough to judge a change, Claude can fetch the full content of any file in the repo (line-numbered) to see the surrounding function or class.
- **Post the review back to GitHub** — once the review is written, Claude can submit it directly as a comment on the PR.

## Setup

### Prerequisites

- Python >= 3.12
- [uv](https://docs.astral.sh/uv/) for dependency management
- A GitHub [personal access token](https://github.com/settings/tokens) (repo read access, plus `public_repo`/`repo` scope if you want to post comments)
- An [Anthropic API key](https://console.anthropic.com/settings/keys) with available credits

### Installation

```bash
git clone https://github.com/Djax05/AI_code_reviewer.git
cd AI_code_reviewer
uv sync
```

### Environment variables

Create a `.env` file in the project root (never commit this file):

```
ANTHROPIC_API_KEY=your-anthropic-api-key
GITHUB_TOKEN=your-github-personal-access-token
```

## Usage

Verify your keys and GitHub access are working:

```bash
uv run python test_setup.py
```

Check that a repo/PR is reachable with your token before running the full agent:

```bash
uv run python check_pr.py
```
(Edit `OWNER` and `REPO` at the top of the file first.)

Run the full agent against a real PR (uses Claude API credits):

```bash
uv run python agents.py
```
(Edit the `review_pr(...)` call at the bottom of `agents.py` to point at your target repo and PR number.)

Run the same pipeline with a scripted/mocked Claude — exercises the real MCP connection and GitHub calls without spending API credits:

```bash
uv run python test_agent_free.py
```
(Edit `OWNER`, `REPO`, and `PR_NUMBER` at the top of the file first.)

## Example output

A real run of `test_agent_free.py` against [PR #1 in Djax05/Sentiment-Analysis](https://github.com/Djax05/Sentiment-Analysis/pull/1). The GitHub calls below are genuine (real MCP server, real PyGithub requests); only Claude's response is scripted, since this script exists to verify the pipeline without spending API credits:

```
🔧 REAL tool call: get_pull_request
   Input: {'repo': 'Djax05/Sentiment-Analysis', 'pr_number': 1}
   ✅ GitHub returned: PR #1: refactor(config): centralize duplicated constants in app/config.py
      Author: Djax05, State: closed, Branch: refactor/centralize-config -> main

🔧 REAL tool call: get_pr_diff
   Input: {'repo': 'Djax05/Sentiment-Analysis', 'pr_number': 1}
   ✅ GitHub returned: ------ app/config.py ------
      +10 additions -47 deletions

FINAL OUTPUT
## [MOCK REVIEW]
This is a scripted response — no API was called.
If you can read this, your ENTIRE pipeline works:
MCP connection ✅  Tools ✅  GitHub ✅  Loop ✅
Add credits and swap in the real Claude to go live!
```

For an actual Claude-written review, run `agents.py` instead — it follows the same flow but sends real requests to the Anthropic API and produces a genuine written review of the code changes.

## Project structure

```
server.py           MCP server — exposes GitHub PR tools to Claude
agents.py            Agent client — runs the agentic review loop
check_pr.py          Sanity check for GitHub token/repo/PR access
test_setup.py        Sanity check for both API keys
test_agent_free.py   End-to-end test with a mocked Claude (no API cost)
```
