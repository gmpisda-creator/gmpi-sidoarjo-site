import hashlib
import io
import json
import tarfile
import unittest
from verify_drive_backup import validate_archive
from run_backup import PROJECT


class ArchiveTests(unittest.TestCase):
    def fixture(self, corrupt=False, extra=None):
        db = b'PGDMP-example-test-only'
        obj = b'example photo'
        key = 'objects/' + hashlib.sha256(b'test\0example.png').hexdigest()
        manifest = {'format': 1, 'project': PROJECT,
                    'database_sha256': hashlib.sha256(db).hexdigest(),
                    'objects': [{'bucket': 'test', 'key': 'example.png', 'local': key,
                                 'size': len(obj), 'sha256': hashlib.sha256(obj).hexdigest()}]}
        entries = [('database.dump', db), ('manifest.json', json.dumps(manifest).encode()),
                   (key, b'wrong' if corrupt else obj)]
        if extra:
            entries.append((extra, b'test'))
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w:gz') as archive:
            for name, data in entries:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        return buffer.getvalue()

    def test_valid(self):
        self.assertEqual(validate_archive(self.fixture()), (b'PGDMP-example-test-only', 1))

    def test_corrupt(self):
        with self.assertRaises(ValueError):
            validate_archive(self.fixture(corrupt=True))

    def test_bad_paths_and_duplicate(self):
        for name in ('../../escape', '/absolute', 'objects/not-a-hash', 'database.dump'):
            with self.assertRaises(ValueError):
                validate_archive(self.fixture(extra=name))
