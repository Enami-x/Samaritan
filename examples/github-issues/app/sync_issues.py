"""Print the open issues of a repository as JSON, for our support dashboard."""

import json
import os
import sys
from urllib.request import Request, urlopen


def fetch(url):
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
    })
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def open_issues(repository):
    base = os.environ["GITHUB_API_URL"]
    issues = fetch(f"{base}/repos/{repository}/issues?state=open&per_page=100")
    return [{"number": issue["number"], "title": issue["title"]} for issue in issues if "pull_request" not in issue]


if __name__ == "__main__":
    print(json.dumps(open_issues(sys.argv[1])))
