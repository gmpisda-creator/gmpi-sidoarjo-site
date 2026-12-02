"""Manual encrypted backup. No credential/data contents may be written to logs."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from urllib.parse import quote, urlparse, unquote, parse_qs

import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession

PROJECT = 'xgyigpfxpzvephfwktoc'
BASE = f'https://{PROJECT}.supabase.co/storage/v1'
DRIVE = 'https://www.googleapis.com/drive/v3'
MAX_BYTES = 512 * 1024 * 1024
MAGIC = b'GMPIBKP1'
ITERATIONS = 600000
STAGE = 'configuration'


def require(ok):
    if not ok:
        raise ValueError('Validation failed')


def key_for(password, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=ITERATIONS).derive(password.encode('utf-8'))


def encrypt(data, password):
    salt, nonce = os.urandom(16), os.urandom(12)
    header = MAGIC + salt + nonce
    return header + AESGCM(key_for(password, salt)).encrypt(nonce, data, header)


def decrypt(data, password):
    require(data[:8] == MAGIC and len(data) >= 52)
    return AESGCM(key_for(password, data[8:24])).decrypt(data[24:36], data[36:], data[:36])


def api(session, method, url, **kwargs):
    response = session.request(method, url, timeout=120, **kwargs)
    response.raise_for_status()
    return response


def permissions_private(session, file_id):
    result = api(session, 'GET', f'{DRIVE}/files/{file_id}/permissions', params={
        'fields': 'permissions(type,role,emailAddress),nextPageToken', 'pageSize': 100}).json()
    require(not result.get('nextPageToken'))
    require(bool(result.get('permissions')))
    require(all(p['type'] == 'user' and p['role'] == 'owner'
                and p.get('emailAddress', '').lower() == 'gmpisda@gmail.com'
                for p in result['permissions']))


def backup_storage(root, secret):
    session = requests.Session()
    session.headers['apikey'] = secret
    buckets = api(session, 'GET', BASE + '/bucket').json()
    require(isinstance(buckets, list))
    records, total, seen = [], 0, set()
    for bucket in buckets:
        bid = bucket['id']
        pending = ['']
        while pending:
            prefix = pending.pop()
            require((bid, prefix) not in seen)
            seen.add((bid, prefix))
            offset = 0
            while True:
                items = api(session, 'POST', BASE + '/object/list/' + quote(bid, safe=''), json={
                    'prefix': prefix, 'limit': 100, 'offset': offset,
                    'sortBy': {'column': 'name', 'order': 'asc'}}).json()
                require(isinstance(items, list))
                for item in items:
                    name = prefix + item['name']
                    if item.get('id') is None:
                        pending.append(name + '/')
                        continue
                    # Physical filenames are hashes; original keys stay in the manifest.
                    local = 'objects/' + hashlib.sha256((bid + '\0' + name).encode()).hexdigest()
                    path = root / local
                    require(not path.exists())
                    digest = hashlib.sha256()
                    size = 0
                    with api(session, 'GET', BASE + '/object/' + quote(bid, safe='') + '/' + quote(name, safe='/'), stream=True) as response:
                        with path.open('wb') as output:
                            for chunk in response.iter_content(1024 * 1024):
                                total += len(chunk)
                                size += len(chunk)
                                require(total <= MAX_BYTES)
                                digest.update(chunk)
                                output.write(chunk)
                    expected = (item.get('metadata') or {}).get('size')
                    if expected is not None:
                        require(size == int(expected))
                    records.append({'bucket': bid, 'key': name, 'local': local, 'size': size,
                                    'sha256': digest.hexdigest(), 'metadata': item.get('metadata')})
                if len(items) < 100:
                    break
                offset += len(items)
    return buckets, records



def database_environment(uri):
    """PGDATABASE is a database name, not a connection-URI transport."""
    parsed = urlparse(uri)
    require(parsed.scheme in ('postgres', 'postgresql') and parsed.password and parsed.username)
    require(parsed.hostname and (parsed.hostname.endswith('.supabase.co') or parsed.hostname.endswith('.supabase.com')))
    require(PROJECT in unquote(parsed.username) or parsed.hostname == f'db.{PROJECT}.supabase.co')
    require(not parsed.fragment and parsed.path.startswith('/') and len(parsed.path) > 1)
    require('[YOUR-PASSWORD]' not in uri)
    # Fail rather than silently discard URI options. Never weaken TLS.
    options = parse_qs(parsed.query, strict_parsing=True)
    require(set(options) <= {'sslmode'})
    sslmode = options.get('sslmode', ['require'])
    require(len(sslmode) == 1 and sslmode[0] in ('require', 'verify-ca', 'verify-full'))
    return {
        'PGHOST': parsed.hostname, 'PGPORT': str(parsed.port or 5432),
        'PGUSER': unquote(parsed.username), 'PGPASSWORD': unquote(parsed.password),
        'PGDATABASE': unquote(parsed.path[1:]), 'PGSSLMODE': sslmode[0],
        'PGCONNECT_TIMEOUT': '30',
    }


def database_failure_code(error):
    """Return only fixed labels, never echo provider output or extracted values."""
    text = error.decode('utf-8', errors='replace').lower()
    rules = [
        ('DB_LOCAL_SOCKET', ('/var/run/postgresql', '/tmp/.s.pgsql')),
        ('DB_AUTH_FAILED', ('password authentication failed', 'authentication failed')),
        ('DB_POOLER_USER', ('tenant or user not found',)),
        ('DB_VERSION_MISMATCH', ('server version mismatch', 'aborting because of server version')),
        ('DB_PERMISSION_DENIED', ('permission denied', 'must be owner', 'must be superuser')),
        ('DB_DNS_FAILED', ('could not translate host name', 'name or service not known')),
        ('DB_CONNECTION_TIMEOUT', ('connection timed out', 'timeout expired')),
        ('DB_CONNECTION_REFUSED', ('connection refused', 'network is unreachable')),
        ('DB_TLS_FAILED', ('ssl error', 'ssl connection', 'certificate verify failed')),
        ('DB_CONNECTION_LIMIT', ('too many connections', 'maxclients', 'remaining connection slots')),
        ('DB_URI_INVALID', ('invalid uri', 'invalid percent-encoded', 'invalid integer value', 'invalid connection option')),
        ('DB_LOCK_TIMEOUT', ('lock timeout', 'canceling statement due to statement timeout')),
    ]
    for code, patterns in rules:
        if any(pattern in text for pattern in patterns):
            return code
    return 'DB_EXPORT_UNCLASSIFIED'


def main():
    global STAGE
    os.umask(0o077)
    database = os.environ['BACKUP_DATABASE_URL']
    password = os.environ['BACKUP_ENCRYPTION_PASSWORD']
    secret = os.environ['BACKUP_SUPABASE_SECRET_KEY']
    info = json.loads(os.environ['BACKUP_GOOGLE_DRIVE_CREDENTIALS'])
    pg_env = database_environment(database)
    require(len(password) >= 24)
    require(secret.startswith('sb_secret_'))
    require(info.get('token_uri') == 'https://oauth2.googleapis.com/token' and info.get('refresh_token'))
    require(set(info.get('scopes', [])) == {'https://www.googleapis.com/auth/drive.file'})
    credentials = Credentials.from_authorized_user_info(info)
    drive = AuthorizedSession(credentials)
    STAGE = 'Drive account verification'
    about = api(drive, 'GET', DRIVE + '/about', params={'fields': 'user(emailAddress)'}).json()
    require(about['user']['emailAddress'].lower() == 'gmpisda@gmail.com')
    with tempfile.TemporaryDirectory(prefix='gmpi-backup-') as temp:
        root = Path(temp)
        (root / 'objects').mkdir()
        STAGE = 'database export'
        # Only environment variable names reach Docker arguments; never values.
        env = dict(os.environ, **pg_env)
        docker_env = [arg for name in pg_env for arg in ('-e', name)]
        dump = root / 'database.dump'
        with dump.open('wb') as output:
            result = subprocess.run(['docker', 'run', '--rm', *docker_env,
                            'postgres:17', 'pg_dump', '--format=custom', '--no-owner', '--no-acl',
                            '--lock-wait-timeout=60000'], env=env, stdout=output,
                           stderr=subprocess.PIPE, check=False, timeout=900)
        if result.returncode != 0:
            print('Database diagnostic: ' + database_failure_code(result.stderr))
            raise RuntimeError('Database export failed')
        require(0 < dump.stat().st_size <= MAX_BYTES)
        STAGE = 'database archive validation'
        with dump.open('rb') as source:
            subprocess.run(['docker', 'run', '--rm', '-i', 'postgres:17', 'pg_restore', '--list'],
                           stdin=source, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=120)
        STAGE = 'Storage export'
        buckets, records = backup_storage(root, secret)
        require(dump.stat().st_size + sum(x['size'] for x in records) <= MAX_BYTES)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        manifest = {'format': 1, 'project': PROJECT, 'created_utc': stamp,
                    'database_sha256': hashlib.sha256(dump.read_bytes()).hexdigest(),
                    'buckets': buckets, 'objects': records,
                    'limitations': ['Logical pg_dump, no ownership or grants; not a physical/platform backup.',
                                    'Storage and database are not an atomic snapshot. Pause administrative writes during backup.',
                                    'Auth configuration, edge functions, secrets and custom roles require separate recovery configuration.',
                                    'Archive integrity checks are not a restoration test.']}
        (root / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
        STAGE = 'encryption and integrity validation'
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w:gz') as archive:
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    archive.add(path, arcname=path.relative_to(root).as_posix())
        plaintext = buffer.getvalue()
        encrypted = encrypt(plaintext, password)
        require(decrypt(encrypted, password) == plaintext)
        del plaintext, buffer
        STAGE = 'private Drive folder'
        matches = api(drive, 'GET', DRIVE + '/files', params={
            'q': "trashed = false and mimeType = 'application/vnd.google-apps.folder' and appProperties has { key='gmpiBackup' and value='v1' }",
            'fields': 'files(id),nextPageToken', 'pageSize': 100}).json()
        require(not matches.get('nextPageToken') and len(matches['files']) <= 1)
        if matches['files']:
            folder_id = matches['files'][0]['id']
        else:
            folder_id = api(drive, 'POST', DRIVE + '/files', json={
                'name': 'GMPI Backup - Privat', 'mimeType': 'application/vnd.google-apps.folder',
                'appProperties': {'gmpiBackup': 'v1'}}, params={'fields': 'id'}).json()['id']
        permissions_private(drive, folder_id)
        STAGE = 'encrypted Drive upload'
        response = api(drive, 'POST', 'https://www.googleapis.com/upload/drive/v3/files',
                       params={'uploadType': 'resumable', 'fields': 'id'},
                       headers={'X-Upload-Content-Type': 'application/octet-stream',
                                'X-Upload-Content-Length': str(len(encrypted))},
                       json={'name': f'gmpi-{stamp}.gmpibak', 'parents': [folder_id],
                             'appProperties': {'gmpiBackup': 'v1'}})
        location = response.headers['Location']
        require(urlparse(location).scheme == 'https' and urlparse(location).hostname == 'www.googleapis.com')
        result = api(drive, 'PUT', location, data=encrypted,
                     headers={'Content-Type': 'application/octet-stream'}).json()
        STAGE = 'uploaded archive verification'
        metadata = api(drive, 'GET', DRIVE + '/files/' + result['id'],
                       params={'fields': 'size,md5Checksum'}).json()
        require(int(metadata['size']) == len(encrypted))
        require(metadata['md5Checksum'] == hashlib.md5(encrypted).hexdigest())
        permissions_private(drive, result['id'])
        print('SUCCESS: encrypted archive uploaded; size/checksum and private permissions verified.')
        print('Folder: GMPI Backup - Privat. No source data deleted. No automatic schedule enabled.')
        print('A restoration test remains necessary before relying on this backup.')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # Never print raw exception text: providers can echo keys, database URLs or data.
        print('FAILED at stage: ' + STAGE + '. No source data was deleted. Review configuration privately.')
        raise SystemExit(1)
