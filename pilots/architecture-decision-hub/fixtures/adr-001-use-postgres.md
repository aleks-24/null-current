---
id: "001"
title: Use PostgreSQL as the default datastore
status: accepted
date: 2026-10-01
deciders: ["Alice"]
---

# Use PostgreSQL as the default datastore

## Context

The service needs a reliable, queryable datastore. Early sketches used files and in-memory maps, but concurrent updates and reporting make that unsustainable.

## Decision

Use PostgreSQL as the default datastore for all persisted data.

## Consequences

- Operations team must run and back up a PostgreSQL instance.
- Migrations must be checked into version control.
- SQLite remains acceptable for local developer testing only.
