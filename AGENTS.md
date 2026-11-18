# Working on Null Current

- Prefer built-in Docker Compose features and the smallest change that solves the problem. Reuse existing code. Keep docs short and show commands people actually run.
- Keep Office behind Cloudflare Access with a founder-only policy and origin token validation. Bind recovery ports to loopback and keep PostgreSQL private. Keep credentials, mail, and backups out of Git and logs.
- Keep the default deployment free of usage-based services. Ask before adding a paid plan, enabling overages, or connecting billed API credentials. The mail worker is opt-in, with automatic replies off by default.
- Pin images. Review and test updates before deploying. Use `ops/up.sh` to start Office and keep encrypted recovery data portable to a clean Linux Docker host.
- Check affected paths before shipping. For deployment changes, verify startup, local health, and the Cloudflare sign-in gate. Test recovery with an isolated deployment when changing the backup format.
- Public product design and implementation belong to Paperclip. Explorer owns the design, Builder owns implementation, and Independent Reviewer owns visual acceptance. If any owner cannot run, record the blocker and recover the role. Taking over product work requires the founder’s explicit instruction.
