from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from platforms.youtube import key_vault as kv


class KeyVaultTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'win32', 'Actual Windows DPAPI required')
    def test_windows_roundtrip_ciphertext_and_forget(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'nested' / 'youtube-api-key.dpapi'
            vault = kv.KeyVault(path)
            fake = 'not_a_real_google_key_123456789'
            self.assertIsNone(vault.load())
            vault.save(fake)
            ciphertext = path.read_bytes()
            self.assertTrue(ciphertext.startswith(kv._MAGIC))
            self.assertNotIn(fake.encode(), ciphertext)
            self.assertNotIn(fake.encode('utf-16-le'), ciphertext)
            self.assertEqual(kv.KeyVault(path).load(), fake)
            vault.save(fake + '_replacement')
            self.assertEqual(vault.load(), fake + '_replacement')
            self.assertEqual(list(path.parent.iterdir()), [path])
            vault.forget()
            vault.forget()
            self.assertIsNone(vault.load())

    @unittest.skipUnless(sys.platform == 'win32', 'Actual Windows DPAPI required')
    def test_corrupt_or_failed_encryption_keeps_existing_blob(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'key.dpapi'
            vault = kv.KeyVault(path)
            corrupt = kv._MAGIC + b'sensitive-looking-invalid-data'
            path.write_bytes(corrupt)
            with self.assertRaises(kv.KeyVaultError) as load_error:
                vault.load()
            self.assertNotIn('sensitive-looking', str(load_error.exception))
            with patch.object(kv, '_dpapi', side_effect=OSError('never surface this')):
                with self.assertRaises(kv.KeyVaultError) as save_error:
                    vault.save('fake')
            self.assertNotIn('never surface this', str(save_error.exception))
            self.assertEqual(path.read_bytes(), corrupt)
            with self.assertRaises(kv.KeyVaultError):
                vault.save('invalid key')

    def test_non_windows_fails_closed(self):
        with patch.object(kv.sys, 'platform', 'linux'):
            vault = kv.KeyVault('should-not-exist.dpapi')
            for op in (vault.load, lambda: vault.save('fake'), vault.forget):
                with self.assertRaisesRegex(kv.KeyVaultError, 'only in a Windows'):
                    op()
