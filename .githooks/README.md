# .githooks

Repo-tracked git hooks. Git does not use this directory automatically — each clone
must be pointed at it once:

```sh
git config core.hooksPath .githooks
```

Verify with `git config core.hooksPath` (should print `.githooks`).

## commit-msg

Strips AI attribution trailers from commit messages so the commit log reflects the
author only:

- `Co-Authored-By: Claude ...` / any `Co-Authored-By:` line pointing at `anthropic.com`
- `Claude-Session:` links
- `🤖 Generated with [Claude Code ...`

Genuine human `Co-authored-by:` trailers are left alone. The hook never fails: on any
error it leaves the message untouched and the commit still goes through.

Two layers back this up — `.claude/settings.json` sets `attribution.commit` to empty so
the trailers are not generated in the first place; this hook catches anything that slips
past (a tool on an older config, or a session started before that file existed).
