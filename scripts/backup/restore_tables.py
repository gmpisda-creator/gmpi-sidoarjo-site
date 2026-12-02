"""Isolated recovery of public application tables/data, not the Supabase platform."""
import re
import subprocess
import time
import uuid
from pathlib import Path
from run_backup import require


def selected_entries(toc):
    selected = []
    tables = []
    # Restore the one known pure CHECK dependency from the archive, preserving
    # its original definition/order. Never substitute a stub or drop the CHECK.
    # Other functions, triggers, policies, ACLs and managed schemas stay excluded.
    check_function = re.compile(r'^\d+; \d+ \d+ FUNCTION public valid_activity_album\(text\[\]\) .+$')
    pattern = re.compile(r'^\d+; \d+ \d+ (TABLE DATA|TABLE|SEQUENCE OWNED BY|SEQUENCE SET|SEQUENCE|DEFAULT|TYPE) public ([a-z_][a-z_0-9]*) (.+)$')
    for line in toc.splitlines():
        if check_function.fullmatch(line):
            selected.append(line)
            continue
        match = pattern.match(line)
        if match:
            selected.append(line)
            if match.group(1) == 'TABLE':
                tables.append(match.group(2))
    require(bool(tables) and len(tables) == len(set(tables)))
    require({'member_cards', 'member_registrations'} <= set(tables))
    return '\n'.join(selected) + '\n', sorted(tables)


def copy_counts(sql):
    counts = {}
    current = None
    for line in sql.splitlines():
        if current is not None:
            if line == r'\.':
                current = None
            else:
                counts[current] += 1
        else:
            match = re.fullmatch(r'COPY public\.([a-z_][a-z_0-9]*) \(.*\) FROM stdin;', line)
            if match:
                current = match.group(1)
                require(current not in counts)
                counts[current] = 0
    require(current is None)
    return counts


PHASE = 'not started'


class RestoreTestFailure(Exception):
    """Only fixed, non-sensitive diagnostic labels are allowed here."""


def failure_label(error):
    text = error.decode('utf-8', errors='replace').lower()
    for label, patterns in (
        ('SERVER_NOT_READY', ('connection refused', 'the database system is starting up', 'no such file or directory')),
        ('DATABASE_MISSING', ('database "restore_test" does not exist',)),
        ('ALBUM_CHECK_FUNCTION_MISSING', ('function public.valid_activity_album',)),
        ('DEPENDENCY_MISSING', ('does not exist', 'could not access file')),
        ('PERMISSION_DENIED', ('permission denied',)),
        ('DUPLICATE_OBJECT', ('already exists',)),
        ('UNSUPPORTED_PARAMETER', ('unrecognized configuration parameter',)),
        ('ARCHIVE_VERSION', ('unsupported version', 'server version mismatch')),
        ('DATA_CONSTRAINT', ('violates', 'invalid input syntax')),
    ):
        if any(pattern in text for pattern in patterns):
            return label
    return 'COMMAND_FAILED'


def run(cmd, **kwargs):
    # Never echo SQL output or database errors, which may contain member information.
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              check=True, timeout=600, **kwargs).stdout
    except subprocess.CalledProcessError as error:
        raise RestoreTestFailure(f'{PHASE}: {failure_label(error.stderr)}') from None
    except subprocess.TimeoutExpired:
        raise RestoreTestFailure(f'{PHASE}: TIMEOUT') from None


def _restore_tables(dump, directory):
    global PHASE
    PHASE = "read archive table of contents"
    name = 'gmpi-restore-' + uuid.uuid4().hex
    mount = ['--mount', f'type=bind,src={directory},dst=/backup,readonly']
    base = ['docker', 'run', '--rm', '--network=none', *mount, 'postgres:17']
    toc = run([*base, 'pg_restore', '--list', '/backup/database.dump']).decode()
    PHASE = "select application table entries"
    selected, tables = selected_entries(toc)
    (Path(directory) / 'tables.list').write_text(selected, encoding='utf-8')
    PHASE = "read archived COPY data"
    data_sql = run([*base, 'pg_restore', '--data-only', '--use-list=/backup/tables.list',
                    '--file=-', '/backup/database.dump']).decode('utf-8')
    PHASE = "compare archive table inventory"
    expected = copy_counts(data_sql)
    require(set(expected) == set(tables))
    del data_sql
    try:
        PHASE = "start isolated database"
        run(['docker', 'run', '-d', '--name', name, '--network=none',
             '-e', 'POSTGRES_HOST_AUTH_METHOD=trust', '-e', 'POSTGRES_DB=restore_test',
             *mount, 'postgres:17'])
        # Trust is confined to an ephemeral, network-disabled container with no ports.
        # Init uses a temporary socket-only server. TCP readiness waits for the final server.
        PHASE = "wait for final database server"
        ready = False
        for _ in range(60):
            probe = subprocess.run(['docker', 'exec', name, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres',
                                    '-d', 'restore_test'], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=10)
            if probe.returncode == 0:
                ready = True
                break
            time.sleep(1)
        require(ready)
        PHASE = "install test database extensions"
        run(['docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'restore_test',
             '-v', 'ON_ERROR_STOP=1', '-c',
             'CREATE SCHEMA extensions; CREATE EXTENSION pgcrypto WITH SCHEMA extensions; CREATE EXTENSION "uuid-ossp" WITH SCHEMA extensions;'])
        PHASE = "restore application tables and data"
        run(['docker', 'exec', name, 'pg_restore', '-U', 'postgres', '-d', 'restore_test',
             '--exit-on-error', '--single-transaction', '--no-owner', '--no-acl',
             '--use-list=/backup/tables.list', '/backup/database.dump'])
        PHASE = "compare restored row counts"
        for table in tables:
            result = run(['docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'restore_test',
                          '-At', '-v', 'ON_ERROR_STOP=1', '-c', f'SELECT count(*) FROM public."{table}";'])
            require(int(result.strip()) == expected[table])
        result = run(['docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'restore_test',
                      '-At', '-v', 'ON_ERROR_STOP=1', '-c',
                      'SELECT count(*) FROM (SELECT card_token FROM public.member_cards GROUP BY card_token HAVING count(*) > 1) AS duplicates;'])
        require(int(result.strip()) == 0)
        return len(tables), sum(expected.values())
    finally:
        subprocess.run(['docker', 'rm', '-f', '-v', name], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=60, check=False)


def restore_tables(dump, directory):
    try:
        return _restore_tables(dump, directory)
    except RestoreTestFailure:
        raise
    except Exception:
        raise RestoreTestFailure(f'{PHASE}: VALIDATION_FAILED') from None
