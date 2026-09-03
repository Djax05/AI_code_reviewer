import os
from dotenv import load_dotenv
from anthropic import Anthropic
from github import Github, Auth


load_dotenv(override=True)

anthropic_key = os.getenv("ANTHROPIC_API_KEY")
github_token = os.getenv("GITHUB_TOKEN")

print("Anthropic key loaded:",
      "YES" if anthropic_key else "NO - check your .env")
print("Github token loaded",
      "YES" if github_token else "NO - check you .env")

client = Anthropic()
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=50,
    messages=[{"role": "user", "content": "Say hello in 5 words."}]
)
print("Claude responded:    ", response.content[0].text)

auth = Auth.Token(github_token)
gh = Github(auth=auth)
user = gh.get_user()
print("Github logged in as:  ", user.login)
