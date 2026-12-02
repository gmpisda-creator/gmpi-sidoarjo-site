# GMPI Backup — daily 02.00 WIB

Owner-approved daily schedule: `0 19 * * *` UTC, equivalent to 02.00 WIB
(Asia/Jakarta) the following day. GitHub schedules may be delayed or skipped;
this is not an exact-time guarantee. Runs use the default branch (main).
Manual workflow_dispatch remains available on main. No automatic deletion,
retention rotation is configured. Custom success/failure email requires the
App Password setup below; it is not active until configured. All existing
archives are retained. Until email and quota monitoring are confirmed,
check Actions results and available Drive space regularly; silence is not success.
GitHub may disable scheduled workflows in public repositories after 60 days of
repository inactivity. To pause, disable the workflow in Actions (also disables
manual runs) or remove its schedule via reviewed change.

 Four GitHub repository
secrets are required: BACKUP_DATABASE_URL (session pooler URI),
BACKUP_ENCRYPTION_PASSWORD (at least 24 characters; keep separately for recovery),
BACKUP_SUPABASE_SECRET_KEY (dedicated sb_secret_ key), and
BACKUP_GOOGLE_DRIVE_CREDENTIALS (authorized-user JSON from authorize_drive.py).
Never put their values in Git, logs, screenshots, or chat.

The workflow checks the Google account is gmpisda@gmail.com, exports a PostgreSQL
custom archive with PostgreSQL 17 tools, inventories/downloads all Storage buckets,
creates an encrypted archive and uploads it to an app-created folder
`GMPI Backup - Privat`. Existing folders/files must have only the official owner's
permission; unexpected sharing stops the workflow. drive.file scope does not let
this app adopt arbitrary folders created through the Arena connector.

Encryption format: GMPIBKP1 (8 bytes), salt (16), nonce (12), then AES-256-GCM
ciphertext including tag. Entire 36-byte header is authenticated. Key derivation:
PBKDF2-HMAC-SHA256, 600000 iterations, UTF-8 password. Decryption is checked locally;
Drive size and MD5 metadata verify upload. This is NOT proof of database restoration.
The job caps total logical dump plus downloaded objects at 512 MiB and fails
instead of silently omitting data. There is no automatic removal of older backups;
review Drive quota regularly and before extra manual runs. A failed verification after
upload may leave an encrypted file in Drive; inspect it before retrying.

## Recovery and limitations

Keep the source system unchanged while taking each snapshot (no registrations,
photo changes, issuance, etc.). pg_dump provides a database snapshot, but Storage
is downloaded afterwards and does not share that transaction. Stop writes for a
consistent cross-service backup. The script checks downloaded sizes but cannot
guarantee cross-service consistency during concurrent writes.

This is a logical database and Storage backup, NOT a complete Supabase platform
image. Ownership and grants are deliberately not restored by this dump. Custom
roles/passwords, project auth settings, edge functions and their secrets, API keys,
cron runtime state and project infrastructure require separate reviewed recovery
configuration. The SQL migrations and corrected manually applied SQL must also be
preserved. A permission/version error in pg_dump fails the job, never yields success.
Do not import blindly into an existing live project.

For offline inspection, install requirements.txt locally, download the encrypted
archive, then run `python restore_archive.py ARCHIVE.gmpibak NEW_PRIVATE_FOLDER`.
The password is prompted without echo. This decrypts and validates object/database
hashes without touching any database. Output includes personal data: do not sync it
to shared folders. Test database restoration only on a separate isolated database,
with compatible extensions and reviewed schema/role setup. Recreate Storage buckets
with original privacy settings and policies, and upload objects to their original
bucket/key paths listed in manifest.json. Never make private buckets public.
Verify table counts, card tokens, photos and access control in the isolated restore.
The isolated table-recovery rehearsal passed on run #3. This is not a full
Supabase/application/security recovery test. The owner approved daily 02.00 WIB
backups with all archives retained and email setup deferred. Quota monitoring and
failure notification remain operational gaps; do not treat this as unattended
recovery readiness. No write lock is imposed on production during scheduled runs.

Restrict repository write access: collaborators who can change workflows can use
repository secrets. Do not enable pull_request or pull_request_target triggers for
this backup. No plaintext artifacts are uploaded to GitHub. Runner temporary files
are removed on ordinary completion/failure and the hosted runner is ephemeral.

## Local tests

`python -m unittest discover -s scripts/backup -p 'test_*.py'`

Mock/non-sensitive encryption tests cover roundtrip, wrong password, header changes
and ciphertext tampering. Production credentials are not used by these tests.

## Verify an existing Drive archive (manual)

`backup-verify.yml` uses only the Drive credential and encryption password, NOT
production database or Storage credentials. It checks the newest app-tagged archive
in the private app folder, downloads it, compares size/MD5, authenticates decryption,
checks every object's SHA-256 and database hash, rejects unsafe/duplicate/unexpected
archive paths, and reads the entire database archive with pg_restore to /dev/null
inside a network-disabled container. Temporary plaintext is removed on exit. No
Google files are written or deleted. Safe results appear in the GitHub job summary.
This is round-trip archive validation, NOT an isolated database restoration test.

## Isolated application-table recovery test

`backup-restore-test.yml` downloads and validates the same latest encrypted archive,
then restores public TABLE/TYPE/SEQUENCE/DEFAULT and data entries into a fresh
PostgreSQL 17 container. No network, published ports, production connection secret,
or Storage key is available to the container. Trust authentication applies only
inside this disposable container. The test compares every public table row count
against COPY records in the archive and checks for duplicate card tokens. The
container and its anonymous data volume are deleted in a finally block. Temporary
plaintext is never uploaded as an artifact; raw errors/rows are suppressed.

This is intentionally a LIMITED data recovery rehearsal, not full disaster recovery.
It excludes functions, constraints/indexes, triggers, RLS, ACLs, auth/storage managed
schemas and Supabase services. Do NOT use this test's database as an application or
production replacement. A pass cannot certify access control or application behavior.
Unsupported table types/default dependencies cause failure rather than skipped rows.
Full Supabase recovery and authorization tests remain pending. Recovery tests remain manual.

Recovery dependency correction: public.activity_posts has an inline CHECK calling
public.valid_activity_album(text[]). The TOC selector now includes exactly that
archived function signature in its original order. It does not invent a function,
remove the CHECK, or include other application functions. Inline CHECK constraints
in table definitions remain enforced during data load. Earlier wording that all
constraints/functions were excluded was too broad: only other functions and
post-data constraints/indexes are excluded. Missing unknown dependencies still fail.

## Email setup (Gmail, no paid service)

The separate `notify` job runs after the backup job, including backup failure, using
only `BACKUP_GMAIL_APP_PASSWORD`. It has no database, Storage, Drive or encryption
secrets. Sender and recipient are fixed to gmpisda@gmail.com. Emails contain only
status and the run link, never archives or member data. Without the secret the job
reports EMAIL NOT CONFIGURED and leaves backups operational. Delivery failure makes
the notify job fail; inspect the separate backup job for the actual backup result.

Owner setup (never send credentials in chat):
1. Sign in to the official Google account and enable Google 2-Step Verification.
2. Open https://myaccount.google.com/apppasswords and create an App Password named
   `GMPI Backup GitHub`. Do NOT use the normal Google account password.
3. In repository Settings → Secrets and variables → Actions → New repository secret,
   use Name `BACKUP_GMAIL_APP_PASSWORD` and paste the generated App Password into Secret.
4. Run the backup workflow manually once on main. Check both backup and notify jobs,
   then the official inbox/spam folder. SMTP acceptance does not guarantee delivery.

If Google does not offer App Passwords (account/security policy restrictions), stop
and choose another mail provider rather than weakening account security. Revoke the
App Password to disable sending; delete the GitHub secret as well. Keep all previous
backup secrets unchanged. This email is a best-effort run-result notice: no workflow
run means no email. Scheduler outages, skipped schedules, forced cancellation and
GitHub runner outages may prevent notification. Independent missed-run monitoring
and Drive quota alerts are not implemented.
