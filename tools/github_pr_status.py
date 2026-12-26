"""List open pull requests for a public GitHub repository.

Usage:
    python -m tools.github_pr_status
    python -m tools.github_pr_status --repo owner/name
"""

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


def list_open_pull_requests(repository):
    parts = repository.split("/")
    if len(parts) != 2 or not all(parts):
        raise ValueError("Repository must use owner/name format.")

    owner, name = (quote(part, safe="") for part in parts)
    url = f"https://api.github.com/repos/{owner}/{name}/pulls?state=open&per_page=100"
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "f1-race-pipeline-pr-status",
    })
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description="Show open GitHub pull requests.")
    parser.add_argument("--repo", default="zeynepalkoc/f1-race-pipeline", help="Public repository as owner/name")
    args = parser.parse_args()
    try:
        pull_requests = list_open_pull_requests(args.repo)
    except (ValueError, HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
        print(f"Could not load pull requests: {error}", file=sys.stderr)
        return 1

    if not pull_requests:
        print("No open pull requests.")
        return 0
    for pr in pull_requests:
        state = "draft" if pr["draft"] else "open"
        print(f"#{pr['number']} [{state}] {pr['title']}")
        print(f"  {pr['html_url']}")
    if len(pull_requests) == 100:
        print("Showing up to 100 results; additional pages are not included.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
