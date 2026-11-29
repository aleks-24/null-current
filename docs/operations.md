# Operations

Build with `python apps/portfolio/build.py --out <empty-preview-directory>`, validate with `python ops/check-portfolio.py <preview-directory>`, then serve using `python -m http.server 8765 --bind 127.0.0.1 --directory <preview-directory>`.

For a public candidate, add `--origin https://studio.nullcurrent.com` to both build and check. Review the exact output on desktop and phone, including keyboard and no-match paths. Founder approval precedes publishing.

GPT Sol prepares a short task file with objective and acceptance criteria, then runs `ops/worker.ps1 -Task <task-file> -Base <git-ref> -AllowedPath <path>`. The worker uses a separate checkout. Sol inspects its diff and runs checks before accepting it. OpenCode and its provider authentication must be available locally. Keep credentials out of task files and Git.

The studio uses Cloudflare Worker `null-current-portfolio`. Preserve the existing route and free-only operating model. Verify the artifact, access and rollback path before deployment. Normal email delivery is independent of the retired mail automation.
