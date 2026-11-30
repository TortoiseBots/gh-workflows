#!/usr/bin/env python3
"""Post one release to Discord through DISCORD_WEBHOOK_URL.

Without --thread-id the message goes to the webhook's channel; with it, into
that thread or forum post. Skips quietly when the webhook is not set.
"""

import argparse
import json
import os
import urllib.request


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--notes", required=True, help="Markdown file with the release notes")
    p.add_argument("--thread-id", default="")
    p.add_argument("--zip", default="", help="Name of the release's zip asset, if any")
    args = p.parse_args()

    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook:
        print("No DISCORD_WEBHOOK_URL secret, skipping the Discord post")
        return

    release_url = f"https://github.com/{args.repo}/releases/tag/{args.tag}"
    notes = open(args.notes, encoding="utf-8").read().strip()
    if len(notes) > 3900:
        notes = notes[:3900].rsplit("\n", 1)[0] + f"\n\n[Full list on GitHub]({release_url})"
    embed = {
        "title": f"{args.name} {args.tag}",
        "url": release_url,
        "description": notes,
        "color": 0x2ECC71,
        "footer": {"text": args.repo},
    }
    if args.zip:
        download = f"https://github.com/{args.repo}/releases/download/{args.tag}/{args.zip}"
        embed["fields"] = [{"name": "Download (.zip)", "value": f"[{args.zip}]({download})"}]

    url = webhook.split("?")[0] + (f"?thread_id={args.thread_id}" if args.thread_id else "")
    req = urllib.request.Request(
        url,
        data=json.dumps({"username": f"{args.name} Releases", "embeds": [embed]}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "TortoiseBots-Release-Notifier/1.0"},
    )
    urllib.request.urlopen(req, timeout=15)
    print(f"Posted {args.tag} to Discord")


if __name__ == "__main__":
    main()
