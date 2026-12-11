import os
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from github import Github, Auth

load_dotenv(override=True)

mcp = FastMCP("AI Code Reviewer")


github_token = os.getenv("GITHUB_TOKEN")
auth = Auth.Token(github_token)
gh = Github(auth=auth)

@mcp.tool()
def get_pull_request(repo:str, pr_number:int) -> str:
    """
    Fetches the title, body, author, state, and list of changed files
    for a Github pull request. Use this first to understand what a PR is about before reviewing the code changes.

    Args:
        repo: The Github repo in 'owner/repo' format, e.g.
        'django/django'
        pr_number: The pull request number, e.g. 42
    """

    repository = gh.get_repo(repo)
    pr = repository.get_pull(pr_number)
    files_changed = [f.filename for f in pr.get_files()]

    return f"""
PR #{pr_number}: {pr.title}
Author: {pr.user.login}
State: {pr.state}
Branch: {pr.head.ref} -> {pr.base.ref}

Description: {pr.body or 'No description provided.'}
Files changed ({len(files_changed)}):
{chr(10).join(f' -{f}' for f in files_changed)}
"""

@mcp.tool()
def get_pr_diff(repo: str, pr_number: int) -> str:
    """
    Returns the full code diff for a pull request - every line added (+)
    or removed (-) accross all changed files. Use this to review the actual code changes in the PR.

    Args:
        repo :   The GitHub repo in 'owner/repo' format
        pr_number: The pull request number
    """

    repository = gh.get_repo(repo)
    pr = repository.get_pull(pr_number)
    diff_output = []

    for file in pr.get_files():
        patch = file.patch or "(binary files or no text changes)"
        diff_output.append(f"""
------ {file.filename} ------
+{file.additions} additions -{file.deletions} deletions

{patch}
""")

    if not diff_output:
        return "No file changes found in this PR."

    return "\n".join(diff_output)


@mcp.tool()
def get_file_content(repo: str, file_path: str, branch: str = "main") -> str:
    """
    Fetches the full content of a files from a GitHub repository.
    Use this when the diff alone is not enough context - for example,
    to see the full function or class that surrounds a changed line.

    Args:
        repo: The GitHub repo in 'owner/repo' format
        file_path: Path to the file, e.g. 'src/auth/token.py'
        branch: The branch to read from (default: 'main')
    """

    repository = gh.get_repo(repo)
    file_content = repository.get_contents(file_path, ref=branch)
    content = file_content.decoded_content.decode("utf-8")

    numbered_lines = [
        f"{str(i).rjust(4)} | {line}"
        for i, line in enumerate(content.splitlines(), 1)
    ]

    return f"""
{'-' * 60}
{chr(10).join(numbered_lines)}
"""

@mcp.tool()
def post_review_comment(repo: str, pr_number: int, body: str) -> str:
    """
    Posts a review comment on a GitHub pull request. Call this after 
    you have finished analysing the PR and are ready to submit your code review.
    The comment will appear on the PR on GitHub.

    Args:
        repo: The Github repo in 'owner/repo' format
        pr_number: The pull request number
        body: The full review comment text in mardown format
    """

    repository = gh.get_repo(repo)
    pr = repository.get_pull(pr_number)
    comment = pr.create_issue_comment(body)

    return f"Review posted successfully, View it at: {comment.html_url}"

if __name__ == '__main__':
    mcp.run(transport="stdio")
