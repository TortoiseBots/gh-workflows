# gh-workflows

Shared GitHub Actions workflows for the TortoiseBots repositories. A project keeps only a short caller workflow; the logic lives here and every project picks up changes from `main` on its next run.

Made for educational purposes.

## Release

[`.github/workflows/release.yml`](.github/workflows/release.yml) is a manual release:

1. Runs the project's tests, if it has any.
2. Picks the version: patch, minor or major bump, or a custom `X.Y.Z` / `X.Y.Z-beta`. A suffix makes it a pre-release; an existing tag is refused.
3. Writes the release notes: the `CHANGELOG.md` section for that version if there is one, otherwise the merged pull requests rewritten in plain language by the model, otherwise GitHub's plain list of pull requests.
4. Publishes the GitHub release.
5. Posts it to Discord: into a thread or forum post when `discord_thread_id` is set, otherwise into the webhook's channel.

With `toc` set it is an **addon release**: it also writes the version into the `.toc` (and `version_lua`), adds the notes to the top of `CHANGELOG.md` when the file exists, commits that to `main`, and attaches an installable zip named after the repository.

Without `toc` it only tags `main`; no file in the project changes.

### Caller

`.github/workflows/release.yml` in the project:

```yaml
name: Release

on:
  workflow_dispatch:
    inputs:
      bump:
        type: choice
        description: Release increment
        options: [patch, minor, major, custom]
        default: patch
      custom_version:
        description: Custom version (X.Y.Z or X.Y.Z-beta), used instead of the bump when filled in
        required: false
        default: ""

concurrency:
  group: release

jobs:
  release:
    if: github.actor == 'Sagiroth'
    permissions:
      contents: write
    uses: TortoiseBots/gh-workflows/.github/workflows/release.yml@main
    with:
      name: MyProject
      bump: ${{ inputs.bump }}
      custom_version: ${{ inputs.custom_version }}
      # Addons only:
      # toc: MyAddon.toc
      # test_packages: lua5.1
      # test_command: lua5.1 tests/regression.lua .
      # discord_thread_id: "123456789012345678"
    secrets: inherit
```

### Inputs

| Input | Default | Meaning |
| --- | --- | --- |
| `name` | required | Name in the release title and the Discord post |
| `bump` | `patch` | `patch`, `minor`, `major` or `custom` |
| `custom_version` | empty | Used instead of the bump when set |
| `toc` | empty | Addon `.toc` file; turns on the addon release |
| `version_lua` | empty | Lua file whose `VERSION = "..."` gets the new version |
| `zip_exclude` | `tests tools docs knowledge .github .gitignore .luacheckrc` | Paths left out of the addon zip |
| `test_packages` | empty | apt packages the tests need |
| `test_command` | empty | Shell commands run first; a failure stops the release |
| `discord_thread_id` | empty | Thread or forum post for the Discord post |

### Secrets and variables

| Name | Kind | Where |
| --- | --- | --- |
| `DISCORD_WEBHOOK_URL` | secret | Per project (one webhook per Discord channel); an organisation secret for the addons forum. Missing = no Discord post. |
| `OPENCODE_API_KEY` | secret | Organisation. Missing = GitHub's plain list of pull requests. |
| `OPENCODE_ENDPOINT`, `OPENCODE_MODEL` | variable | Organisation. `OPENCODE_REASONING_EFFORT` is optional. |
