# Security policy

## Reporting
Please report vulnerabilities privately via GitHub **Security → Report a vulnerability** (private advisory), not in a
public issue. Expect an acknowledgement within 7 days.

## What the tools may and may not do
- Read: your footage, CapCut's draft folder, CapCut's resource cache (names/paths of downloaded resources).
- Write: only the workspace, the scratch folder, `media_dir` (inside ~/Movies) and NEW draft folders in CapCut's draft
  folder via `install_draft.sh` (with a before/after snapshot).
- Never: network access (no script calls the internet), credentials, logins, purchases, publishing, deleting user
  projects, `sudo`. `install.sh --update` runs `git pull --ff-only` only.
- Scripts run with `python3 -I` (isolated from environment and user site-packages).

## For contributors
No secrets, personal data, private brand data or copyrighted media in commits; CI scans for common secret patterns and
personal paths. Generated files (`bin/`, scratch, QA reports) are git-ignored.
