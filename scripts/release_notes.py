#!/usr/bin/env python3
"""Write the release notes for one version to a file.

Order: the CHANGELOG.md section for the version, else GitHub's list of merged
pull requests by title.
With --prepend-changelog, notes that did not come from CHANGELOG.md are also
added to the top of CHANGELOG.md when the file exists.
"""

import argparse
import datetime
import pathlib
import re
import subprocess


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
        notes = github_notes(args.repo, tag, args.target) or "Maintenance release."
        if args.prepend_changelog:
            prepend_changelog(changelog, tag, notes)
    pathlib.Path(args.out).write_text(notes + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
