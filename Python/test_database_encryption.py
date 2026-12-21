import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from scripts import database_encryption as enc


class EncryptionTests(unittest.TestCase):
    def test_password_quoting(self):
        self.assertEqual(enc.sqlcipher_key_statement("a'b"), "PRAGMA key = 'a''b'")

    def test_raw_key_format(self):
        key = "ab" * 32
        self.assertEqual(enc.sqlcipher_key_statement(key), "PRAGMA key = \"x'" + key + "'\"")

    def test_empty_and_nul_rejected(self):
        for key in ("", "a\x00b"):
            with self.assertRaises(ValueError):
                enc.sqlcipher_key_statement(key)

    def test_missing_database_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.db"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(enc.DatabaseEncryption(path).connect_unencrypted())
            self.assertFalse(path.exists())

    @unittest.skipUnless(enc.SQLCIPHER_AVAILABLE, "SQLCipher driver not installed")
    def test_sqlcipher_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            password = "test'password"
            connection = enc.sqlcipher.connect(str(path))
            try:
                connection.execute(enc.sqlcipher_key_statement(password))
                connection.execute("CREATE TABLE fixture (id INTEGER)")
                connection.commit()
            finally:
                connection.close()
            with enc.DatabaseEncryption(str(path)) as helper:
                self.assertTrue(helper.connect_encrypted(password))


if __name__ == "__main__":
    unittest.main()
