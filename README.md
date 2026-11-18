# Null Current

[Office](https://office.nullcurrent.com/office) runs on bubuntu behind Cloudflare Access. Docker Compose runs the app, database, proxy and tunnel.

## Start Office

From PowerShell:

```powershell
ssh -t bubuntu 'cd ~/null-current && bash ops/up.sh'
```

Docker starts the containers automatically after a reboot. Use the command above if they were stopped manually. Run `bash ops/compose.sh --profile edge ps` on the server to check their status.

## Back up and move

1. Import your GPG public key on the server. Keep the private key and its recovery copy off the server. Run `bash ops/backup.sh <fingerprint>` from the checkout. Office is briefly unavailable during the snapshot.
2. Copy the encrypted archive from `backup/` to a separate device. It contains the database, Paperclip files, mail queue when present, and deployment secrets. Back up before updates and moves.
3. On a fresh Linux host with Docker Compose, Git, GPG and Python 3, clone the private repo. Import the GPG recovery key temporarily and run `bash ops/restore.sh /path/to/backup.tar.gpg` on a backup you created. Use the Git revision printed by the restore command if it asks for a different one.
4. To move production, stop writes on the old host before the final backup with `bash ops/compose.sh --profile mail stop bridge paperclip`. Restore on the new host and check `curl -fsS http://127.0.0.1:3100/api/health`. Stop the old tunnel with `bash ops/compose.sh --profile edge stop tunnel`, then run `bash ops/up.sh` on the new host.

## Start from scratch

On Linux, clone the repo using a read-only deploy key. Run `bash ops/init.sh && bash ops/up.sh`. Use SSH port forwarding to reach Paperclip on `localhost:3100` and claim the owner account. See [Paperclip owner setup](https://github.com/paperclipai/paperclip-docs/blob/main/docs/reference/cli/setup-commands.md).

For remote access, use Cloudflare Free. Set the tunnel origin to `http://proxy:8080`, protect the entire Office hostname with Access for your email, and enable origin token validation. Store the tunnel token in `secrets/tunnel_token`. Set `PAPERCLIP_PUBLIC_URL=https://office.nullcurrent.com`, `PAPERCLIP_ALLOWED_HOSTNAMES=office.nullcurrent.com,localhost`, and, after claiming the owner, `PAPERCLIP_AUTH_DISABLE_SIGN_UP=true` in `.env`. Run `bash ops/up.sh` again. [Cloudflare Tunnel origin settings](https://developers.cloudflare.com/tunnel/reference/origin-parameters/#access)

## Optional mail

The [CEO mail workflow](ops/mail.md) is off by default. Office runs without API keys for mail or AI. Run `python3 -m unittest discover -s tests` to check the bridge locally. The GitHub Actions check runs on demand.

## Public site

Run `python3 ops/build-public.py /tmp/null-current-public` with a new output directory. Serve the output with any static host. The Workshop Atlas keeps source dates and forecasts in `apps/workshop/innovation/ledger.json`. After verifying an outcome, record its boolean result, UTC timestamp and evidence URL in the question’s `resolution` field.
