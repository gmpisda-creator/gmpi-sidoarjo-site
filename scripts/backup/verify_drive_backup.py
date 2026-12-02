"""Read-only round-trip validation of newest app-owned Drive backup.
No Supabase credentials are accepted or needed. No database restoration is performed.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession
from run_backup import DRIVE, MAX_BYTES, PROJECT, api, decrypt, permissions_private, require

STAGE = 'configuration'


def validate_archive(data):
    """Validate before extracting; allow only the documented flat backup layout."""
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        members = archive.getmembers()
        names = [member.name for member in members]
        require(len(names) == len(set(names)))
        require(sum(member.size for member in members) <= MAX_BYTES + 16 * 1024 * 1024)
        for member in members:
            name = member.name
            is_object = (name.startswith('objects/') and len(name) == 72
                         and all(c in '0123456789abcdef' for c in name[8:]))
            require(member.isfile() and (name in ('database.dump', 'manifest.json') or is_object))
        require('database.dump' in names and 'manifest.json' in names)
        require(archive.getmember('manifest.json').size <= 16 * 1024 * 1024)
        manifest = json.load(archive.extractfile('manifest.json'))
        require(manifest['format'] == 1 and manifest['project'] == PROJECT)
        database = archive.extractfile('database.dump').read()
        require(database.startswith(b'PGDMP'))
        require(hashlib.sha256(database).hexdigest() == manifest['database_sha256'])
        expected = {'database.dump', 'manifest.json'}
        keys = set()
        for record in manifest['objects']:
            require(record['local'] not in expected)
            require((record['bucket'], record['key']) not in keys)
            keys.add((record['bucket'], record['key']))
            local = 'objects/' + hashlib.sha256((record['bucket'] + '\0' + record['key']).encode()).hexdigest()
            require(record['local'] == local)
            expected.add(local)
            content = archive.extractfile(local).read()
            require(len(content) == record['size'])
            require(hashlib.sha256(content).hexdigest() == record['sha256'])
        require(set(names) == expected)
        return database, len(manifest['objects'])


def main():
    global STAGE
    os.umask(0o077)
    info = json.loads(os.environ['BACKUP_GOOGLE_DRIVE_CREDENTIALS'])
    require(info.get('token_uri') == 'https://oauth2.googleapis.com/token')
    require(set(info.get('scopes', [])) == {'https://www.googleapis.com/auth/drive.file'})
    drive = AuthorizedSession(Credentials.from_authorized_user_info(info))
    STAGE = 'Drive account and folder verification'
    about = api(drive, 'GET', DRIVE + '/about', params={'fields': 'user(emailAddress)'}).json()
    require(about['user']['emailAddress'].lower() == 'gmpisda@gmail.com')
    folders = api(drive, 'GET', DRIVE + '/files', params={
        'q': "trashed=false and mimeType='application/vnd.google-apps.folder' and appProperties has {key='gmpiBackup' and value='v1'}",
        'fields': 'files(id),nextPageToken', 'pageSize': 100}).json()
    require(not folders.get('nextPageToken') and len(folders['files']) == 1)
    folder = folders['files'][0]['id']
    permissions_private(drive, folder)
    files = api(drive, 'GET', DRIVE + '/files', params={
        'q': f"'{folder}' in parents and trashed=false and mimeType!='application/vnd.google-apps.folder' and appProperties has {{key='gmpiBackup' and value='v1'}}",
        'orderBy': 'createdTime desc', 'pageSize': 1,
        'fields': 'files(id,size,md5Checksum,createdTime)'}).json()['files']
    require(len(files) == 1)
    latest = files[0]
    require(0 < int(latest['size']) <= MAX_BYTES + 16 * 1024 * 1024)
    permissions_private(drive, latest['id'])
    STAGE = 'encrypted archive download'
    content = bytearray()
    with api(drive, 'GET', DRIVE + '/files/' + latest['id'], params={'alt': 'media'}, stream=True) as response:
        for chunk in response.iter_content(1024 * 1024):
            content.extend(chunk)
            require(len(content) <= int(latest['size']))
    require(len(content) == int(latest['size']))
    require(hashlib.md5(content).hexdigest() == latest['md5Checksum'])
    STAGE = 'decryption and all file checksums'
    database, count = validate_archive(decrypt(bytes(content), os.environ['BACKUP_ENCRYPTION_PASSWORD']))
    restored = None
    STAGE = 'PostgreSQL archive read test'
    with tempfile.TemporaryDirectory(prefix='gmpi-verify-') as temporary:
        dump = Path(temporary) / 'database.dump'
        dump.write_bytes(database)
        # Read the entire dump, not only its table of contents. Discard SQL output.
        # No server is started or connected to, and no source URL/key is provided.
        with dump.open('rb') as source:
            subprocess.run(['docker', 'run', '--rm', '-i', '--network=none',
                            'postgres:17', 'pg_restore', '--file=/dev/null'],
                           stdin=source, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=600)
        if os.environ.get('GMPI_TEST_TABLE_RESTORE') == '1':
            from restore_tables import restore_tables
            STAGE = 'isolated application table restore and row counts'
            restored = restore_tables(dump, temporary)
    summary = ('PASS: latest Drive archive downloaded and decrypted; all file hashes verified.\n'
               f'Storage objects verified: {count}. PostgreSQL archive fully read.\n'
               'No production data changed. No archive deleted.\n'
               'NOT YET TESTED: full Supabase restoration, application behavior, and restored access policies.\n'
               'Automatic scheduling remains disabled.\n')
    if restored is not None:
        summary += (f'PASS isolated application table restore: {restored[0]} tables; {restored[1]} rows. Counts match archive COPY data; card tokens have no duplicates.\n'
                    'LIMITED SCOPE: public table definitions/data plus the archived album CHECK validator. Inline CHECKs are retained. Other functions, post-data constraints/indexes, triggers, RLS policies, managed auth/storage schemas and live application behavior are NOT restored or tested.\n'
                    'Temporary database removed; production credentials were not provided.\n')
    print(summary)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        Path(os.environ['GITHUB_STEP_SUMMARY']).write_text(summary, encoding='utf-8')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        from restore_tables import RestoreTestFailure
        detail = (" Diagnostic: " + str(error)) if isinstance(error, RestoreTestFailure) else ""
        message = 'FAILED archive verification stage: ' + STAGE + '. No source data changed.' + detail
        print(message)
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            Path(os.environ['GITHUB_STEP_SUMMARY']).write_text(message, encoding='utf-8')
        raise SystemExit(1)
