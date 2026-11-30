#!/usr/bin/env python3
"""Write the release notes for one version to a file.

Order: the CHANGELOG.md section for the version, else GitHub's list of merged
pull requests rewritten in plain language by the model (OPENCODE_API_KEY,
OPENCODE_ENDPOINT, OPENCODE_MODEL), else that list as it is.
With --prepend-changelog, notes that did not come from CHANGELOG.md are also
added to the top of CHANGELOG.md when the file exists.
"""

import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request
import uuid


def changelog_section(path, version):
    if not path.exists():
        return ""
    out, inside = [], False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line[3:].strip().lstrip("v").split(" ")[0] == version
            continue
        if inside:
            if line.strip() == "---":
                break
            out.append(line)
    return "\n".join(out).strip()


def github_notes(repo, tag, target):
    result = subprocess.run(
        ["gh", "api", "-X", "POST", f"repos/{repo}/releases/generate-notes",
         "-f", f"tag_name={tag}", "-f", f"target_commitish={target}", "--jq", ".body"],
        capture_output=True, text=True, check=True)
    return result.stdout.strip()


def rewrite_with_model(name, repo, notes):
    key = os.environ.get("OPENCODE_API_KEY", "").strip()
    endpoint = os.environ.get("OPENCODE_ENDPOINT", "").strip()
    model = os.environ.get("OPENCODE_MODEL", "").strip()
    if not (key and endpoint and model):
        print("No model configured, using GitHub's list of pull requests")
        return ""
    system_prompt = (
        f"You write release notes for {name} (https://github.com/{repo}).\n"
        "Rules:\n"
        "1. Group the changes under short '### Category' headers; only categories that have changes.\n"
        "2. One plain-language bullet per change saying what is different for the person using it.\n"
        "3. End each bullet with the pull request link exactly as it appears in the input.\n"
        "4. Skip pure housekeeping (version bumps, CI-only tweaks) unless nothing else changed.\n"
        "5. Output only the markdown, no introduction or sign-off."
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Rewrite these merged pull requests as release notes:\n\n{notes}"},
        ],
        "temperature": 0.3,
    }
    effort = os.environ.get("OPENCODE_REASONING_EFFORT", "").strip()
    if effort:
        payload["reasoning_effort"] = effort
    url = endpoint if endpoint.endswith("/chat/completions") else endpoint.rstrip("/") + "/chat/completions"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}",
        # The endpoint rejects the default urllib agent.
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "x-opencode-session": str(uuid.uuid4()),
    })
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read())["choices"][0]["message"]["content"].strip()
    except Exception as e:  # The release must not fail because of the model.
        print(f"Model call failed, using GitHub's list of pull requests: {e}", file=sys.stderr)
        return ""


def prepend_changelog(path, tag, notes):
    if not path.exists():
        return
    content = path.read_text(encoding="utf-8")
    section = f"## {tag} ({datetime.date.today().isoformat()})\n\n{notes}\n\n---\n\n"
    first = re.search(r"^## ", content, re.MULTILINE)
    if first:
        content = content[:first.start()] + section + content[first.start():]
    else:
        content = content.rstrip() + "\n\n" + section
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
    print(f"Added {tag} to {path}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--name", required=True, help="Display name of the project")
    p.add_argument("--repo", required=True, help="owner/name")
    p.add_argument("--version", required=True, help="X.Y.Z or X.Y.Z-suffix")
    p.add_argument("--target", required=True, help="Commit the release points at")
    p.add_argument("--out", required=True)
    p.add_argument("--changelog", default="CHANGELOG.md")
    p.add_argument("--prepend-changelog", action="store_true")
    args = p.parse_args()

    tag = f"v{args.version}"
    changelog = pathlib.Path(args.changelog)
    notes = changelog_section(changelog, args.version)
    if notes:
        print("Notes from CHANGELOG.md")
    else:
        listed = github_notes(args.repo, tag, args.target)
        full_line = next((l for l in listed.splitlines() if l.startswith("**Full Changelog**")), "")
        notes = ""
        if "https://github.com/" in listed.replace(full_line, ""):
            notes = rewrite_with_model(args.name, args.repo, listed)
            if notes and full_line:
                notes += f"\n\n{full_line}"
        notes = notes or listed or "Maintenance release."
        if args.prepend_changelog:
            prepend_changelog(changelog, tag, notes)
    pathlib.Path(args.out).write_text(notes + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
