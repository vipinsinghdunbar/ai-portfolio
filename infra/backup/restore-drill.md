# Restore drill (monthly, and before every major release)

1. `restic snapshots --tag nightly` and pick the latest.
2. `restic restore <id> --target /tmp/restore`.
3. Start a throwaway Postgres container and `pg_restore` each dump into it.
4. Point a staging API at the restored database and run the smoke suite.
5. Record duration and result in `project-state/SESSION_LOG.md`. Target: restore under 60 minutes, data loss at most 24 hours (RPO 24 h, RTO 1 h).
