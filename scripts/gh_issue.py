#!/usr/bin/env python3
"""scripts/gh_issue.py: komentar status episode ke GitHub Issue (tanpa efek bila token/nomor kosong)."""
import os

import requests


def comment(issue_no, body: str) -> bool:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    try:
        number = int(str(issue_no).strip())
    except (TypeError, ValueError):
        return False
    if not (token and repo and number):
        return False
    try:
        r = requests.post(
            f"https://api.github.com/repos/{repo}/issues/{number}/comments",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
            json={"body": body},
            timeout=30,
        )
        return r.status_code < 300
    except requests.RequestException:
        return False
