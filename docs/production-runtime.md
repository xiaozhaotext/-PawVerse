# P6 Production Runtime Baseline

This release adds fail-fast production configuration validation. It does not claim that a payment provider, object-storage service, managed database, or production deployment has been connected.

## Required environment

Set these values in the process environment or a deployment secret manager; never commit real credentials:

- `PAW_ENV=production`
- `PAW_ALLOWED_ORIGINS=https://app.example.com,https://admin.example.com` (exact HTTPS origins only; no paths and no wildcard)
- `DATABASE_URL=...` (explicit database URL; use a separately provisioned database and backup policy)
- `PAW_SESSION_COOKIE_SECURE=true`

Production startup fails if the environment, origin allowlist, explicit database URL, or Secure cookie requirement is invalid. Session cookies remain HttpOnly and SameSite=Strict; production additionally sets Secure.

## Development

When `PAW_ENV` is unset, the application uses development mode and the existing localhost origins. This preserves local Windows development behavior.

## Verified backup workflow

For the current SQLite desktop/local deployment, stop the application and run `python scripts/backup.py`. The command creates a timestamped ZIP containing a consistent SQLite snapshot, recursively collected media/model files, schema version, per-file SHA-256 hashes, and a manifest. It then verifies the archive CRC, every recorded checksum, and the database integrity. Use `python scripts/backup.py --verify <archive.zip>` to re-check an existing archive. One-time password-reset token files are deliberately excluded. The tool refuses non-SQLite `DATABASE_URL` values; PostgreSQL production backups must use a database-native backup/snapshot procedure and have not yet been implemented here.

Do not treat a successful archive verification as a completed restore drill. Restore testing into an isolated directory/environment remains a release gate.

## Deployment checklist

1. Provision the database and storage volumes before deployment.
2. Put credentials in the hosting platform's secret store and restrict access to the runtime identity.
3. Terminate TLS at a trusted reverse proxy and set only the public HTTPS origins in `PAW_ALLOWED_ORIGINS`.
4. Run Alembic migrations as a controlled release step; take a verified backup first.
5. Verify login cookie flags, cross-origin rejection, file upload/download permissions, and account isolation in the deployed environment.
6. Test restore into a separate environment before accepting production traffic.
7. Configure PostgreSQL-native scheduled backups, retention, encryption, and restore validation; the bundled backup utility intentionally supports SQLite only.

## Explicitly not included yet

- No payment gateway adapter or real payment settlement.
- No S3-compatible object storage adapter.
- No automatic production database migration at application startup.
- No claim of a completed production deployment or disaster-recovery drill.
