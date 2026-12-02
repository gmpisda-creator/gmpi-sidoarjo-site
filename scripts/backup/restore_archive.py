"""Offline inspection only. Does NOT connect to or overwrite any database.
Usage: python restore_archive.py backup.gmpibak NEW_OUTPUT_DIRECTORY
Install requirements.txt first. Treat decrypted output as sensitive.
"""
import getpass
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
from run_backup import decrypt


def main():
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    if target.exists():
        raise ValueError('Destination must not exist')
    password = getpass.getpass('Backup encryption password (hidden): ')
    data = decrypt(source.read_bytes(), password)
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        members = archive.getmembers()
        for member in members:
            path = PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or '..' in path.parts or '\\' in member.name or ':' in member.name:
                raise ValueError('Unsafe archive entry')
        target.mkdir(mode=0o700, parents=True)
        for member in members:
            dest = target / member.name
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with dest.open('xb') as output:
                output.write(archive.extractfile(member).read())
    manifest = json.loads((target / 'manifest.json').read_text(encoding='utf-8'))
    if hashlib.sha256((target / 'database.dump').read_bytes()).hexdigest() != manifest['database_sha256']:
        raise ValueError('Database digest mismatch')
    for record in manifest['objects']:
        path = PurePosixPath(record['local'])
        if path.is_absolute() or '..' in path.parts or '\\' in record['local'] or ':' in record['local']:
            raise ValueError('Unsafe manifest')
        content = (target / record['local']).read_bytes()
        if len(content) != record['size'] or hashlib.sha256(content).hexdigest() != record['sha256']:
            raise ValueError('Object digest mismatch')
    print('Archive decrypted and file checksums verified. No database has been restored.')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('Offline validation failed. Keep the original encrypted archive; do not use partial output.')
        raise SystemExit(1)
