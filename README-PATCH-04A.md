# Patch 04A — Structured Backend Backups and Transactional Restore

Target backend revision: `37ca54a25c06950b8e79eb1eae03f40856f5d5c6` (`main`).

This patch replaces full SQL-dump restoration with a data-only `.clinicbackup` archive. It does not run uploaded SQL, `DROP`, `CREATE`, `TRUNCATE`, or disable foreign-key checks.

## Files

Replace the matching backend files and add the new files from this archive:

- `app/services/backup_archive.py` (new)
- `app/services/backup_service.py` (replace)
- `app/services/backup_restore_service.py` (replace)
- `app/core/restore_request_gate.py` (new)
- `app/main.py` (replace)
- `app/routers/realtime.py` (replace)
- `app/routers/backups.py` (replace)
- `tests/test_backup_restore.py` (replace)
- `tests/test_restore_request_gate.py` (new)

No new Python dependency is required; the implementation uses the project's existing SQLAlchemy, PyMySQL, and Python standard library.

## Behavior

- New backups use ZIP-based `.clinicbackup` files with `manifest.json` and one JSON Lines file per mapped table.
- The manifest records the application schema fingerprint, row counts, and SHA-256 checksums.
- Restore validates archive members, checksums, row shapes, schema fingerprint, physical columns/keys, and InnoDB engines before changing data.
- Restore deletes child tables first and inserts parent tables first, without disabling foreign-key checks.
- All data changes are DML in one SQLAlchemy transaction. Any exception before commit rolls back the entire replacement.
- A server-side safety archive is created before restore.
- After the endpoint authenticates the user and verifies restore permission, an ASGI request gate pauses other HTTP requests and waits for their full response lifetimes (including downloads/streaming) to finish. Requests arriving during restore receive HTTP 503 with `Retry-After: 5`; a second authorized restore receives HTTP 409. Unauthenticated requests cannot activate the gate.
- Legacy `.sql` files remain listed, downloadable, and deletable, but are not accepted by the new restore endpoint. They are excluded from automatic retention cleanup so a previous SQL safety file is not silently pruned. New `.clinicbackup` files follow `BACKUP_RETENTION_COUNT`.
- The frontend in the current commit still filters for `.sql`. Do not use the backup/restore UI between applying 04A and 04B; Patch 04B updates the file picker and Tauri save dialog to `.clinicbackup`.

## Important operational limits

- Restore requires every mapped MySQL table to use InnoDB. If not, it fails before deleting any data.
- The archive must match the current application's mapped schema fingerprint. It is not a schema migration tool.
- It restores the 17 SQLAlchemy-mapped application tables. It does not restore triggers, routines, events, views, or other database objects.
- The request gate is process-local. It pauses HTTP requests and rejects new WebSocket handshakes during restore; already-connected WebSockets do not query the database after their initial authentication. Run the API as a single process/worker during restore; the gate cannot stop writes made directly by external database clients or other API worker processes.
- Existing `.sql` backups are retained for download but cannot be restored with this version. Keep the previously created safety SQL file separately until the new restore flow has been validated.
- `auth_sessions` rows are included, matching the existing full database backup behavior. After a successful restore, users may need to sign in again if their current client tokens do not correspond to the restored session state.

## Configuration

Existing settings remain supported:

- `BACKUP_DIR` (default `backups`)
- `BACKUP_RETENTION_COUNT` (default `14`)
- `BACKUP_TIMEOUT_SECONDS` (retained for compatibility; not used for archive generation)
- `BACKUP_RESTORE_MAX_BYTES` (default `2 GiB` upload and generated-archive limit)

New setting:

- `BACKUP_MAX_UNCOMPRESSED_BYTES` (default `4 GiB` maximum expanded archive size)

## Validation

From the backend root:

```powershell
uv run --no-sync pytest -q
```

Then test against a disposable MySQL database using the same restricted application account. Confirm that all mapped tables are InnoDB and that the account has the required `SELECT`, `INSERT`, and `DELETE` privileges. Do not test the first restore against the clinic's working database.
