# Null Current

A private, single-founder Office and CEO email workflow. Docker Compose on a Linux host runs the branded Office entry page, Caddy, Paperclip, PostgreSQL, and a Python worker. Cloudflare Free supplies the Office hostname, TLS, and founder-only browser access. Resend hosts the CEO inbox. The bridge owns email and delivery state and Paperclip owns task execution. The Office and workflow can move to another Linux host using the same Compose file and an encrypted backup.

## Monorepo

The [private repository](https://github.com/aleks-24/null-current) holds the Office page in `apps/office/`, the mail bridge in `bridge/`, the CEO instructions in `ceo.md`, the proxy in `infra/`, and the deployment, checks, and runbooks in `compose.yaml`, `ops/`, `tests/`, and `.github/`. Keep deployment secrets, mail, databases, and encrypted backup bundles outside Git. An off-host backup carries the data and matching secrets. To deploy from Git directly, add a repository-scoped, read-only deploy key to the new host or transfer a checkout over SSH. [GitHub deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys#deploy-keys)

## Bootstrap on bubuntu

From the deployment directory on the server:

```bash
bash ops/init.sh
bash ops/compose.sh up -d --wait db paperclip proxy
bash ops/compose.sh ps
```

The wrapper uses Docker directly when available and otherwise runs `sudo docker compose`. The current `aleks` SSH account needs interactive sudo. Docker's restart policy brings an enabled stack back after reboot when the Docker service starts.

From Windows, keep this terminal open and visit [the local Office](http://localhost:3100):

```powershell
ssh -o ExitOnForwardFailure=yes -N -L 3100:127.0.0.1:3100 bubuntu
```

Open the owner claim link locally and create the founder account and Null Current company. Store the account credentials in your password manager and keep the claim link private. Check `bash ops/compose.sh logs paperclip` for the initial link. If needed, generate one from a separate CLI session using `npx --yes paperclipai@2026.1106.0 auth bootstrap-ceo` in the running Paperclip container. See the [Paperclip bootstrap reference](https://github.com/paperclipai/paperclip-docs/blob/main/docs/reference/cli/setup-commands.md).

To preview branding before DNS cutover, forward port 3080 as well and open [the Office entry page](http://localhost:3080/office). For local Paperclip administration and claim links, use port 3100 until the public URL goes live.

## Accounts and credentials

| Needed | Where it goes |
|---|---|
| Founder email, Resend Inbox UUID, Paperclip company UUID, CEO agent UUID | `.env` as `NC_FOUNDER_EMAIL`, `NC_RESEND_INBOX_ID`, `NC_COMPANY_ID`, and `NC_CEO_AGENT_ID`. Use the UUIDs from the provider dashboards or API. |
| Resend API key with Inbox read and draft-send access | `secrets/resend_key`. Use a dedicated Null Current Resend team when full access is required. |
| Company-scoped Paperclip board automation token | `secrets/paperclip_token`. Use a named, expiring token and record its rotation date. |
| Codex subscription session | Complete the OpenAI connector device sign-in in Paperclip. |
| Cloudflare tunnel run token | `secrets/tunnel_token`, from a tunnel dedicated to the Office. |
| GPG backup recipient | Import your backup public key on `bubuntu`. Keep its private key and recovery copy off the server. |

Use an interactive editor on the server to enter tokens into the mode-0600 files created by `ops/init.sh`. The script generates the database password, signing and encryption keys, and the founder intake code. The tunnel needs only its connector token. Paperclip and the bridge use their own credentials.

### Paperclip and Codex

1. Create a CEO agent using Codex. Select **Legacy runner** for the documented adapter settings, use a dedicated workspace inside `/paperclip`, and set the instructions file to `/opt/null-current/ceo.md`. Set `dangerouslyBypassApprovalsAndSandbox=false` explicitly, turn off search, and leave company connectors disconnected. Verify the runtime probe with these permissions. If the sandbox probe fails, keep dispatch paused while fixing the runtime.
2. Turn on assignment wakeups. Disable periodic heartbeats, set one concurrent run and a five-minute run timeout, and keep the bridge paused during setup.
3. Sign in through the OpenAI connector using the founder's subscription and run Paperclip's agent test. Use an available subscription model with the default reasoning setting for the first pilot.
4. Invite a dedicated automation user to the Null Current company while signup is enabled locally. Give it company-level access to create and assign private issues and read the CEO's run status. Use a separate browser session to approve `auth login --company-id <company UUID>` as that user, then create a named board token with `token board create --company-id <company UUID> --name null-current-mail --ttl-days 90`. The bridge checks that the token's user belongs only to Null Current and lacks instance-admin privileges. See [Paperclip CLI authentication](https://github.com/paperclipai/paperclip-docs/blob/main/docs/reference/cli/authentication.md) and the [OpenAI connector](https://github.com/paperclipai/paperclip-docs/blob/main/docs/connectors/openai.md).

### Resend and the CEO mailbox

1. In Resend, verify `nullcurrent.com` for sending. Add the DNS records Resend gives you. Keep the existing root email route when it serves existing mailboxes.
2. Create a Resend Inbox for `ceo@nullcurrent.com` in forwarding mode. Set a per-address forward at the current mail provider to the Inbox's generated receiving address. Verify an email arrives with the original founder address and plain-text body intact. Keep the inbox's built-in agent off. If the current mail provider cannot forward this address, leave live sending disabled until the intended mail route is established.
3. Set `NC_START_AFTER` in `.env` to the UTC instant from which the bridge may ingest new mail. Its default is the first deployment initialization time. Send each request from the configured founder address with the following first line and a plain-text question beneath it. Retrieve the code from `secrets/intake_code` over SSH and save it privately. Rotate the code if it is disclosed and recreate the bridge to reload it.

```text
Null Current code: <value from secrets/intake_code>
What should we prioritize for the first release?
```

The bridge excludes attachments, rejects a different Reply-To, redacts the intake code before storage, and checks the saved Resend draft for a single recipient before sending. Resend and the sender's mail provider still retain the original mail. Use the address for this single-founder workflow. See [Resend Inbox forwarding](https://resend.com/docs/guides/inboxes/create-inboxes#forward-an-existing-address).

### Cloudflare Free and TransIP

1. Add `nullcurrent.com` to Cloudflare Free, import the complete TransIP DNS zone, and compare the record values, including existing website records and MX, DKIM, SPF, and DMARC. Keep mail records and any MX target DNS-only. TransIP remains the registrar. The domain had a DNSSEC DS record during preflight. Remove the prior DS and verify its removal before switching nameservers. After Cloudflare activates, verify web and mail, then enable Cloudflare DNSSEC and add its replacement DS at TransIP. Save the prior settings so they can be restored if the migration fails.
2. On Zero Trust Free, create an Access self-hosted application for all paths on `office.nullcurrent.com`. Use an explicitly allowed founder email with one-time PIN or your configured identity provider. Create the named tunnel and set the Office route's service to `http://proxy:8080`. Leave the origin Host Header override empty so Caddy and Paperclip see `office.nullcurrent.com`. Enable **Protect with Access** on that origin with the Access application's audience. Leave the server's router ports unchanged.
3. After claiming the owner account, set `PAPERCLIP_PUBLIC_URL=https://office.nullcurrent.com`, `PAPERCLIP_ALLOWED_HOSTNAMES=office.nullcurrent.com,localhost`, and `PAPERCLIP_AUTH_DISABLE_SIGN_UP=true` in `.env`. Put the tunnel run token in `secrets/tunnel_token` and run the command below. Check that a browser outside the home network is challenged by Access and that a signed-in founder reaches Paperclip. The private bootstrap can be recovered over SSH by setting the local public URL back temporarily and recreating Paperclip.

```bash
bash ops/compose.sh --profile edge up -d --wait
```

[Cloudflare domain onboarding](https://developers.cloudflare.com/fundamentals/manage-domains/add-site/) · [Cloudflare origin JWT validation](https://developers.cloudflare.com/tunnel/reference/origin-parameters/#access)

Open [the branded Office](https://office.nullcurrent.com/office) after the cutover. Caddy serves that page and forwards Paperclip requests, including API calls and WebSocket upgrades, on the same host. Cloudflare Tunnel validates the Access token before sending traffic to Caddy. Caddy and Paperclip publish loopback-only ports for SSH recovery, and PostgreSQL has no published port. Verify the unauthenticated request is denied before sharing the URL.

## Mail operations

```bash
bash ops/compose.sh --profile mail build bridge
bash ops/compose.sh --profile mail run --rm bridge check
bash ops/compose.sh --profile mail up -d --wait bridge
bash ops/compose.sh exec bridge python -m bridge status
bash ops/compose.sh exec bridge python -m bridge resume
```

The queue starts paused and `NC_AUTO_REPLY=0` lets the CEO produce a draft without sending. Check the draft and action history before enabling delivery. A dry run leaves its request ready, so mark it held or completed manually before going live if you don't want its draft sent. Enable automatic transmission with `NC_AUTO_REPLY=1` in `.env` and recreate the bridge with `bash ops/compose.sh --profile mail up -d bridge`. Verify a fresh founder email produces one task, one completed run, and one same-thread delivery. Monitor `status` and `ops/compose.sh ps`. The bridge logs provider status codes without tokens or email bodies.

**Take over.** Run `bash ops/compose.sh exec bridge python -m bridge pause`. This waits for any current dispatch cycle to settle. In Paperclip pause the CEO, cancel the run from Live Runs, and verify a terminal status. Reassign the issue to yourself. Use `status` to find the inbound message ID, then run `bash ops/compose.sh exec bridge python -m bridge hold <message UUID>`. Review the delivery history in Resend before manually replying there, especially if a send had already started. Record a note on the issue and run `close <message UUID>` the same way to mark it handled. Resume the CEO and use `resume` to restart intake and dispatch. Protect the JSON produced by `export` as private correspondence.

## Backup, restore, and move

Build the bridge image before the first backup. Run a backup after setup and before upgrades or server moves. Use your GPG **public** key on the server and test decryption with the private key on a separate machine. Copy the `.tar.gpg` to that machine with SCP. The backup takes the application offline briefly to keep the PostgreSQL dump, Paperclip files and SQLite queue consistent. It restarts the previously running app containers and includes `.env` and secret files inside the encrypted archive.

```bash
bash ops/backup.sh <GPG recipient fingerprint>
```

Restore a trusted backup into a clean directory on a Linux Docker host. After decrypting and unpacking, set a fresh `COMPOSE_PROJECT_NAME` and unused loopback ports for `PAPERCLIP_BIND_PORT` and `NC_PROXY_LOCAL_PORT` in the restored `.env`. For a rehearsal, use a local `PAPERCLIP_PUBLIC_URL` on the Paperclip port. Verify restored records over SSH and keep Cloudflare and Resend profiles stopped until cutover.

```bash
bash ops/restore.sh /path/to/null-current.tar.gpg /path/to/new-null-current
cd /path/to/new-null-current
# Edit .env with a unique project name and port.
bash ops/restore-data.sh
```

To move production, pause the old bridge, let in-flight work settle or take over, and make a final backup. Stop the old bridge and tunnel after the snapshot. Restore and verify the new stack, then start the tunnel and mail bridge on the new host. Enable sending only after the final replay and takeover tests. Resend retains the inbox itself. The deployment backup carries processed founder mail, drafts, tasks, and delivery history. Keep the old stack stopped as a rollback target. If the restored bridge has already sent mail, reconcile the Resend thread and transfer the latest database state before rolling back to avoid duplicate replies.
