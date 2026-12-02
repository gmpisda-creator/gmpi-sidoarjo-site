import unittest
from run_backup import encrypt, decrypt, database_failure_code, database_environment, PROJECT


class EncryptionTests(unittest.TestCase):
    def test_roundtrip(self):
        data = b'Example non-sensitive backup contents'
        password = 'test-only-password-not-a-real-secret'
        encrypted = encrypt(data, password)
        self.assertEqual(decrypt(encrypted, password), data)
        self.assertNotEqual(encrypt(data, password), encrypted)
        with self.assertRaises(Exception):
            decrypt(encrypted, 'wrong-password')
        with self.assertRaises(Exception):
            decrypt(encrypted[:-1] + bytes([encrypted[-1] ^ 1]), password)
        with self.assertRaises(Exception):
            decrypt(b'INVALID!' + encrypted[8:], password)



class DiagnosticTests(unittest.TestCase):
    def test_fixed_labels_only(self):
        cases = [
            (b'password authentication failed for user secret-value', 'DB_AUTH_FAILED'),
            (b'Tenant or user not found secret-value', 'DB_POOLER_USER'),
            (b'aborting because of server version mismatch', 'DB_VERSION_MISMATCH'),
            (b'permission denied for table secret-value', 'DB_PERMISSION_DENIED'),
            (b'invalid percent-encoded token secret-value', 'DB_URI_INVALID'),
            (b'arbitrary password and token secret-value', 'DB_EXPORT_UNCLASSIFIED'),
        ]
        for error, expected in cases:
            self.assertEqual(database_failure_code(error), expected)
            self.assertNotIn('secret-value', database_failure_code(error))


class DatabaseEnvironmentTests(unittest.TestCase):
    def test_pooler_uri(self):
        env = database_environment(f'postgresql://postgres.{PROJECT}:example%40pass@aws-0-ap-northeast-2.pooler.supabase.com:5432/postgres?sslmode=require')
        self.assertEqual(env['PGDATABASE'], 'postgres')
        self.assertEqual(env['PGPASSWORD'], 'example@pass')
        self.assertEqual(env['PGPORT'], '5432')
        self.assertTrue(env['PGHOST'].endswith('.pooler.supabase.com'))
        self.assertEqual(env['PGSSLMODE'], 'require')

    def test_direct_uri(self):
        env = database_environment(f'postgresql://postgres:example@db.{PROJECT}.supabase.co/postgres')
        self.assertEqual(env['PGUSER'], 'postgres')
        self.assertEqual(env['PGDATABASE'], 'postgres')

    def test_reject_unsafe_or_unsupported(self):
        base = f'postgresql://postgres.{PROJECT}:example@aws-0-ap-northeast-2.pooler.supabase.com:5432/postgres'
        for uri in (base + '?sslmode=disable', base + '?host=other', base + '#fragment',
                    base.replace('pooler.supabase.com', 'example.com')):
            with self.assertRaises(ValueError):
                database_environment(uri)


if __name__ == '__main__':
    unittest.main()
