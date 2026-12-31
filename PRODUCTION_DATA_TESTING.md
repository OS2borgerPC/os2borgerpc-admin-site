# Local testing with production data

This guide is for `testing/sdb-production-data`. Its [Compose configuration](compose.yaml)
already uses PostgreSQL 18, `postgres18-data` for the database, and
`scripts-restored` for `/media`. No further Compose edits are required.

The original PG17 and `scripts` volumes remain untouched for rollback.
Switching Git branches does **not** switch or reset database contents.

## 1. Prepare and stop the application

Run the commands from the repository root in Bash:

```bash
git switch testing/sdb-production-data
docker --context default compose config --quiet
docker --context default compose stop
```

Do not continue if switching branches or validating Compose fails.
Keep the application and `cron-service` stopped until restoration is complete.
Do not use `docker compose down --volumes`: it would delete project volumes.

Set the backup paths, adjusting these for your own machine:

```bash
DB_DUMP=/home/agnete/291226AdminSiteBackup/db_backup_20261229_020001.sql
MEDIA_ARCHIVE=/home/agnete/291226AdminSiteBackup/admin-media_20261229_0600.tar.gz
RESTORE_LOG=/home/agnete/291226AdminSiteBackup/local-pg18-restore.log

test -r "$DB_DUMP" && test -r "$MEDIA_ARCHIVE"
gzip -t "$MEDIA_ARCHIVE"
```

Both commands must succeed. Never commit backups, restore logs, media files,
or credentials. Share only this guide and the testing configuration.

## 2. Start only PostgreSQL 18

```bash
docker --context default compose up -d db
docker --context default compose exec -T db pg_isready -U bpc -d postgres
```

Repeat the readiness check until it reports `accepting connections`.
If it does not become ready, inspect `docker --context default compose logs db`.

Verify the server version:

```bash
docker --context default compose exec -T db \
  psql -U bpc -d postgres -c 'SELECT version();'
```

It must show PostgreSQL 18. Do not reuse the PG17 data directory with PG18.

## 3. Check the SQL dump

The supplied backup is plain SQL, was dumped using PostgreSQL 18.6, and
assigns ownership to `bpc`, which this Compose setup already creates.
It has no `CREATE DATABASE` or `\connect` commands.

For a different backup, inspect these properties before proceeding:

```bash
head -n 20 "$DB_DUMP"
grep -nE '^(CREATE DATABASE|CREATE ROLE|\\connect|SET SESSION AUTHORIZATION)|OWNER TO' \
  "$DB_DUMP" | head -n 30
```

If it uses other owners, create the missing roles before restoration.
If it creates or switches databases, adapt the restore procedure first.
Custom-format dumps require `pg_restore`, not the `psql` command below.

## 4. Replace the local database

**Destructive:** this deletes the current local PG18 `bpc` database.
It does not affect production or the preserved PG17 volume.

```bash
docker --context default compose exec -T db \
  psql -X -U bpc -d postgres -v ON_ERROR_STOP=1 \
  -c 'DROP DATABASE IF EXISTS bpc WITH (FORCE);' \
  -c 'CREATE DATABASE bpc OWNER bpc TEMPLATE template0;'
```

Only continue if the command succeeds.

## 5. Restore and verify the database

```bash
(umask 077
 docker --context default compose exec -T db \
   psql -X -U bpc -d bpc -v ON_ERROR_STOP=1 \
   < "$DB_DUMP" > "$RESTORE_LOG" 2>&1
)
restore_status=$?
echo "Restore exit code: $restore_status"
tail -n 30 "$RESTORE_LOG"
```

The exit code must be `0`. Otherwise, stop and inspect the log. After fixing
the cause, repeat steps 4 and 5 so the next attempt starts with a clean database.

```bash
docker --context default compose exec -T db \
  psql -X -U bpc -d bpc -v ON_ERROR_STOP=1 \
  -c 'SELECT COUNT(*) AS sites FROM system_site;' \
  -c 'SELECT COUNT(*) AS computers FROM system_pc;' \
  -c 'SELECT COUNT(*) AS scripts FROM system_script;' \
  -c 'SELECT app, name FROM django_migrations ORDER BY id DESC LIMIT 10;'
```

Compare counts with the production backup. Successful restoration alone
does not verify migrations against the upgraded application.

## 6. Check and restore the media archive

```bash
tar -tzf "$MEDIA_ARCHIVE" | head -n 20
```

The supplied archive starts with `./script_uploads/`. Extract it directly
into `/media`, without `--strip-components`. This produces
`/media/script_uploads/...`, matching the database's file paths.

For other archives, check their layout first. Do not extract absolute paths
or entries containing `..` path components.

Restore using a temporary container. Overriding its entrypoint prevents
migrations, superuser creation, and script importing:

```bash
docker --context default compose run --rm --no-deps -T \
  --user 0 --entrypoint sh os2borgerpc-admin \
  -c '
    set -eu
    if [ -n "$(find /media -mindepth 1 -maxdepth 1 -print -quit)" ]; then
      echo "Media volume is not empty; restore aborted." >&2
      exit 1
    fi
    tar -xzpf - -C /media
  ' < "$MEDIA_ARCHIVE"
```

The command must succeed. It preserves archive permissions and ownership.
It refuses to mix the backup with existing files. If the volume is already
populated or extraction fails, leave the application stopped and resolve
that before retrying; do not assume a partial restore is usable.

## 7. Verify media permissions and paths

Run this as the image's normal user, not root:

```bash
docker --context default compose run --rm --no-deps -T \
  --entrypoint sh os2borgerpc-admin \
  -c '
    set -eu
    ls -lah /media
    test -d /media/script_uploads
    find /media -type f | head -n 20
    unreadable=$(find /media -type f ! -readable -print)
    if [ -n "$unreadable" ]; then
      printf "Unreadable files:\n%s\n" "$unreadable" >&2
      exit 1
    fi
  '
```

The command must succeed. Investigate ownership if it fails; do not apply
blanket `chmod 777` permissions. Database records and files must come from
the corresponding production backups.

## 8. Start the application and inspect startup

**Startup modifies the restored database:** it runs migrations, may create
an admin account if none exists, imports the configured core-script commit,
and initializes basic data. This is not a read-only inspection of the backup.

Keep real email, SMS, booking, and citizen-login integrations disabled or
pointed at test services before exercising them. Restored site settings can
contain production integration configuration.

```bash
docker --context default compose up -d db os2borgerpc-admin frontend
docker --context default compose logs -f --since 5m os2borgerpc-admin
```

Press Ctrl+C to stop following logs without stopping the containers.
Check migration results and importer errors or skip messages. Imports are
not individually logged on success, so also inspect scripts in the GUI.

Open <http://localhost:9999>. Use an account from the restored database;
the development admin credentials do not necessarily replace existing accounts.
Verify login, scripts and downloads, uploads, groups, and the workflows under test.

Leave `cron-service` stopped. Its current configuration lacks the database
environment variables and `check_notifications` fails with `KeyError: 'DB_NAME'`.
Notification processing needs separate configuration and testing.

## 9. Stop testing

```bash
docker --context default compose stop
```

The restored volumes persist. To repeat the database restore, use steps 4
and 5. Media extraction requires an empty `scripts-restored` volume.
Keep this branch outside the feature PR chain and do not merge its testing
configuration into production.
