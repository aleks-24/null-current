---
id: "002"
title: Default to SQLite for operational simplicity
status: proposed
date: 2026-11-15
deciders: ["Bob"]
---

# Default to SQLite for operational simplicity

## Context

Running PostgreSQL has added more operational overhead than expected for the current usage profile: backups, connection pooling, and schema migrations consume regular attention.

## Decision

Default to SQLite for production deployments. Keep PostgreSQL as an opt-in option only when concurrent write volume justifies it.

## Consequences

- Backup strategy moves to file-system snapshots.
- Deployment package becomes self-contained.
- The previous decision to standardize on PostgreSQL is superseded.
