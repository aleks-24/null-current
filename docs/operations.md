# Operations

Build with `python apps/portfolio/build.py --out <empty-preview-directory>`, validate with `python ops/check-portfolio.py <preview-directory>`, then serve using `python -m http.server 8765 --bind 127.0.0.1 --directory <preview-directory>`.

For a public candidate, add `--origin https://studio.nullcurrent.com` to both build and check. Review the exact output on desktop and phone, including keyboard and no-match paths. Founder approval precedes publishing.

GPT Sol prepares a short task file with objective and acceptance criteria, then runs `ops/worker.ps1 -Task <task-file> -Base <git-ref> -AllowedPath <path>`. The worker uses a separate checkout. Sol inspects its diff and runs checks before accepting it. OpenCode and its provider authentication must be available locally. Keep credentials out of task files and Git.

For Linux cloud environments, the portable equivalent is `python3 ops/worker.py --task <task-file> --base <git-ref> --allow <path>`; repeat `--allow` for additional paths. It requires OpenCode v1.19.6 on PATH and can read `OPENCODE_GO_API_KEY` from the environment without saving it in Git. The cloud environment, provider authentication, network access, and worker permissions still need an end-to-end test before relying on this workflow. Use a dedicated secret store, restrict who can use the environment, and avoid putting keys in task text, output or logs. A worker process that receives a credential can potentially access it; OpenCode permissions are not an operating-system security boundary.

The studio uses Cloudflare Worker `null-current-portfolio`. Preserve the existing route and free-only operating model. Verify the artifact, access and rollback path before deployment. Normal email delivery is independent of the retired mail automation.
