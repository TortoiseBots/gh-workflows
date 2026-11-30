#!/usr/bin/env python3
"""Mirror one issue event into a Discord thread through DISCORD_WEBHOOK_URL.

An opened issue gets a new message; its id is stored in a hidden comment in
the issue body, so closing or reopening the issue edits that same message.
Reads the issue from the GitHub event file; skips quietly without a webhook.
"""

import argparse
import json
import os
import re
import subprocess
import urllib.error
import urllib.request

HEADERS = {"Content-Type": "application/json", "User-Agent": "TortoiseBots-Issue-Notifier/1.0"}


def call(url, payload, method):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=HEADERS, method=method)
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read()
        return json.loads(body) if body else {}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True)
    p.add_argument("--thread-id", required=True)
    args = p.parse_args()

    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip().split("?")[0]
    if not webhook:
        print("No DISCORD_WEBHOOK_URL secret, skipping the Discord post")
        return

    if not args.thread_id:
        raise SystemExit("No Issues thread: set the DISCORD_ISSUES_THREAD_ID repository variable")
    event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
    action = event.get("action", "opened")
    issue = event["issue"]
    repo = os.environ["GITHUB_REPOSITORY"]
    number, body = issue["number"], issue.get("body") or ""
    sender = event.get("sender", {}).get("login") or issue["user"]["login"]
    labels = ", ".join(l["name"] for l in issue.get("labels", []))

    if action == "closed" and issue.get("state_reason") == "not_planned":
        prefix, color, status = "🚫 [Not Planned] ", 0x95A5A6, f"Closed as not planned by @{sender}"
    elif action == "closed":
        prefix, color, status = "✅ [Completed] ", 0x2ECC71, f"Completed by @{sender}"
    elif action == "reopened":
        prefix, color, status = "🔄 [Reopened] ", 0xE67E22, f"Reopened by @{sender}"
    else:
        prefix, color, status = "🐛 ", 0xE67E22, f"Opened by @{issue['user']['login']}"
    if labels:
        status += f" • 🏷️ {labels}"
    payload = {
        "username": f"{args.name} Issues",
        "embeds": [{
            "title": f"{prefix}Issue #{number}: {issue['title']}"[:256],
            "url": issue["html_url"],
            "description": status,
            "color": color,
        }],
    }

    stored = re.search(r"<!--\s*discord_msg_id:\s*(\d+)\s*-->", body)
    if stored:
        try:
            call(f"{webhook}/messages/{stored.group(1)}?thread_id={args.thread_id}", payload, "PATCH")
            print(f"Updated the Discord message for #{number} ({action})")
            return
        except urllib.error.HTTPError as e:
            print(f"Could not edit the stored message (HTTP {e.code}), posting a new one")

    msg = call(f"{webhook}?wait=true&thread_id={args.thread_id}", payload, "POST")
    print(f"Posted #{number} to Discord")
    new_body = re.sub(r"\s*<!--\s*discord_msg_id:\s*\d+\s*-->\s*", "\n", body).rstrip()
    new_body += f"\n\n<!-- discord_msg_id: {msg['id']} -->\n"
    subprocess.run(["gh", "issue", "edit", str(number), "--repo", repo, "--body", new_body], check=True)


if __name__ == "__main__":
    main()
