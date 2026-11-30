#!/usr/bin/env python3
"""Post one release to Discord through DISCORD_WEBHOOK_URL.

With --changelog-thread-id the full list of changes goes to that thread and a
short announcement linking to it goes to --thread-id; without it the whole
release goes to --thread-id in one message. Skips quietly without a webhook.
"""

import argparse
import json
import os
import urllib.request

MAX_PARTS = 3


def split(text, limit=3900):
    parts, current = [], ""
    for line in text.splitlines():
        if current and len(current) + len(line) + 1 > limit:
            parts.append(current)
            current = ""
        current += line[:limit] + "\n"
    return parts + [current] if current.strip() else parts


def post(webhook, thread_id, username, embed):
    req = urllib.request.Request(
        f"{webhook}?thread_id={thread_id}",
        data=json.dumps({"username": username, "embeds": [embed]}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "TortoiseBots-Release-Notifier/1.0"},
    )
    urllib.request.urlopen(req, timeout=15)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--notes", required=True, help="Markdown file with the release notes")
    p.add_argument("--thread-id", required=True, help="Releases thread or forum post")
    p.add_argument("--changelog-thread-id", default="")
    p.add_argument("--zip", default="", help="Name of the release's zip asset, if any")
    args = p.parse_args()

    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip().split("?")[0]
    if not webhook:
        print("No DISCORD_WEBHOOK_URL secret, skipping the Discord post")
        return

    if not args.thread_id:
        raise SystemExit("No Releases thread: set the DISCORD_RELEASES_THREAD_ID repository variable")
    prerelease = "-" in args.tag
    title = f"{'🧪' if prerelease else '🚀'} {args.name} {args.tag}"
    username = f"{args.name} Releases"
    release_url = f"https://github.com/{args.repo}/releases/tag/{args.tag}"
    notes = open(args.notes, encoding="utf-8").read().strip()
    fields = []
    if args.zip:
        download = f"https://github.com/{args.repo}/releases/download/{args.tag}/{args.zip}"
        fields = [{"name": "📦 Download", "value": f"[{args.zip}]({download})"}]

    if args.changelog_thread_id:
        parts = split(notes)
        if len(parts) > MAX_PARTS:
            # A first release lists every pull request ever merged; keep the thread readable.
            parts = parts[:MAX_PARTS]
            parts[-1] += f"\n🔗 [Full list on GitHub]({release_url})"
        for i, part in enumerate(parts, 1):
            suffix = f" ({i}/{len(parts)})" if len(parts) > 1 else ""
            post(webhook, args.changelog_thread_id, username,
                 {"title": f"📋 {args.name} {args.tag}{suffix}", "url": release_url, "description": part, "color": 0x2ECC71})
        kind = "pre-release" if prerelease else "release"
        description = (f"A new {kind} of **{args.name}** is out.\n\n"
                       f"📝 **What changed:** <#{args.changelog_thread_id}>\n"
                       f"🔗 **[Release on GitHub]({release_url})**")
    else:
        description = notes
        if len(description) > 3900:
            description = description[:3900].rsplit("\n", 1)[0] + f"\n\n🔗 [Full list on GitHub]({release_url})"

    embed = {"title": title, "url": release_url, "description": description,
             "color": 0x3498DB if args.changelog_thread_id else 0x2ECC71, "footer": {"text": args.repo}}
    if fields:
        embed["fields"] = fields
    post(webhook, args.thread_id, username, embed)
    print(f"Posted {args.tag} to Discord")


if __name__ == "__main__":
    main()
