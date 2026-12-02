import unittest
from run_backup import encrypt, decrypt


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


if __name__ == '__main__':
    unittest.main()
