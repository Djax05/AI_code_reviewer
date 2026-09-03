# ============================================================
# check_pr.py — GitHub access detective 🕵️
# ============================================================
# Uses YOUR token (same as server.py) to answer 3 questions:
#   1. Is my token valid?
#   2. Can it see the repo?
#   3. What PRs actually exist, and what are their numbers?
#
# RUN: uv run python check_pr.py
# ============================================================

import os
from github import Github          # PyGithub — same library server.py uses
from dotenv import load_dotenv

load_dotenv(override=True)                      # Load GITHUB_TOKEN from .env

# ── EDIT if needed ──
OWNER = "Djax05"
REPO = "Sentiment-Analysis"

# ── Question 1: Is the token valid? ──
token = os.getenv("GITHUB_TOKEN")
if not token:
    print("❌ No GITHUB_TOKEN found in .env!")
    exit(1)

g = Github(token)
try:
    me = g.get_user().login
    print(f"✅ Token works! Logged in as: {me}")
except Exception as e:
    print(f"❌ Token is invalid or expired: {e}")
    exit(1)

# ── Question 2: Can the token see the repo? ──
try:
    repo = g.get_repo(f"{OWNER}/{REPO}")
    print(f"✅ Repo found: {repo.full_name}")
    print(f"   Private: {repo.private}")
except Exception as e:
    print(f"❌ Cannot access {OWNER}/{REPO}: {e}")
    print("   → Check spelling, or token permissions if repo is private")
    exit(1)

# ── Question 3: What PRs exist? ──
print("\n── Pull Requests (all states) ──")
prs = list(repo.get_pulls(state="all"))
if not prs:
    print("❌ ZERO pull requests exist in this repo!")
    print("   → The PR was never created. Go to:")
    print(f"   https://github.com/{OWNER}/{REPO}/pulls")
else:
    for pr in prs:
        print(f"✅ PR #{pr.number}: '{pr.title}' [{pr.state}]")
    print(f"\n→ Use one of these numbers as PR_NUMBER in test_agent_free.py")
