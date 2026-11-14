# CEO mail setup

1. In Paperclip create a CEO agent with the Codex legacy runner and `/opt/null-current/ceo.md` as instructions. Keep sandbox and approvals enabled, disable search and periodic heartbeats, use one concurrent run with a five-minute timeout, and enable assignment wakeups. Verify the subscription sign-in and runtime before dispatch.
2. Create a dedicated non-admin user in the Null Current company. Sign in as that user and create a company-scoped board token with `token board create --company-id <uuid> --name null-current-mail --ttl-days 90`. Store it in `secrets/paperclip_token`. [Paperclip CLI authentication](https://github.com/paperclipai/paperclip-docs/blob/main/docs/reference/cli/authentication.md)
3. Set up per-address forwarding for `ceo@nullcurrent.com` to a Resend Inbox with its built-in agent off. Keep existing mail routing. Store the Resend key in `secrets/resend_key`. [Resend forwarding](https://resend.com/docs/guides/inboxes/create-inboxes#forward-an-existing-address)
4. Set `NC_FOUNDER_EMAIL`, `NC_RESEND_INBOX_ID`, `NC_COMPANY_ID`, `NC_CEO_AGENT_ID` and `NC_START_AFTER` in `.env`. Keep `NC_AUTO_REPLY=0` for the first run. Send a plain-text request from the founder email starting with `Null Current code: <secrets/intake_code value>`.

```bash
bash ops/compose.sh run --rm --build bridge check
bash ops/compose.sh up -d --wait bridge
bash ops/compose.sh exec bridge python -m bridge resume
```

Inspect the draft before enabling `NC_AUTO_REPLY=1`. Use `hold <message UUID>` to prevent a dry-run draft from being sent later. Apply `.env` changes with `bash ops/compose.sh up -d bridge`.

For manual takeover, run `bash ops/compose.sh exec bridge python -m bridge pause`, pause the CEO in Paperclip, cancel the current run and confirm it ended. Use the bridge's `status` to find the request, then `hold <message UUID>`. Check Resend before replying and use `close <message UUID>` when done. A restore pauses the queue and disables automatic replies.
