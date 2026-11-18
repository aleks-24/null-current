# Operator access

From this Windows account:

```powershell
./ops/paperclip.ps1 -Path cli-auth/me
./ops/paperclip.ps1 -Path companies/93c7de36-7792-43e0-a2f3-c9da80f3a6c1/agents
```

The helper opens a verified, loopback-only SSH tunnel to `bubuntu` and closes it after the request. `state/paperclip-operator.xml` holds a Windows DPAPI-encrypted token, readable by this Windows account. It is excluded from Git. Never copy it to a runner, GitHub workflow, model prompt or shared machine.

This is founder operator access. Paperclip board keys inherit the user's board authority; the company field is audit context, not a security scope. The agents do not receive this key. It expires after 90 days and can be revoked through Paperclip's board API keys. For local revocation, call `./ops/paperclip.ps1 -Method Post -Path cli-auth/revoke-current`, then remove the encrypted file.

Pair again after expiry, revocation or moving to another Windows account/machine. Do not back up this machine-bound credential as a company recovery key. GitHub Secrets are appropriate for a separately scoped deployment workflow, not this interactive operator login.

## Agent runner

Enable the runner from the server checkout with `bash ops/enable-agents.sh`. This creates dedicated SSH keys, starts the runner and proxy, and checks that the runner account lacks access to Office files and can reach OpenCode through the proxy. `bash ops/up.sh` includes the runner once enabled. Paperclip stores the SSH environment and uses a dedicated source workspace for The Workshop.

After moving the deployment, confirm the saved SSH environment probe and run an adapter test before resuming work. The encrypted Office backup covers the server-side workspace and SSH keys. The runner's separate volume is for execution. Commit or save a verified artifact at every handoff so work can be recovered from outside that volume.

## Browser checks

The runner includes Chromium and Playwright for local project previews. See [the browser quick start](../infra/runner/browser/README.md), also installed at `/opt/agent-browser/README.md`. The startup check verifies rendering, keyboard navigation and a screenshot as the agent account.

The current runner also has a verified copy in `/workspace/.agent-browser`, with its own package lock and browser binaries in the runner volume. Use it if the image has not been rebuilt with Chromium.

## Go allowance

The server user's cron runs `poll-go-usage.sh` from `~/.local/share/null-current/go-monitor`. This directory contains the pinned OpenCode CLI, the two usage scripts, and the private Console profile. Pair a fresh profile on a new host, then restore the user cron entry with the workspace ID and the isolated runner host. Only the sanitized `latest.json` is copied to the runner.
