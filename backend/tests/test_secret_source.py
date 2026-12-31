import tempfile
import unittest
from pathlib import Path
from app.secret_source import mounted_secrets
from app.startup_policy import ConfigurationError


class SecretSourceTests(unittest.TestCase):
    def test_read_and_conflicting_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "key"
            path.write_text("synthetic-secret-marker\n")
            self.assertEqual(mounted_secrets({"SECRET_KEY_FILE": str(path)}),
                             {"SECRET_KEY": "synthetic-secret-marker"}) # pragma: allowlist secret -- synthetic negative-test fixture
            with self.assertRaises(ConfigurationError) as caught:
                mounted_secrets({"SECRET_KEY": "synthetic-secret-marker", "SECRET_KEY_FILE": str(path)})
            self.assertNotIn("synthetic-secret-marker", str(caught.exception))

    def test_invalid_files_are_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic-private-path"
            for value in (None, b"", b"\xff", b"a" * 65537, b"abc\x00def"):
                if value is not None:
                    path.write_bytes(value)
                with self.subTest(value_type=type(value).__name__):
                    with self.assertRaises(ConfigurationError) as caught:
                        mounted_secrets({"DB_URL_FILE": str(path)})
                    self.assertNotIn(str(path), str(caught.exception))

    def test_direct_values_preserved(self):
        self.assertEqual(mounted_secrets({"DB_URL": "synthetic", "OTHER": False}),
                         {"DB_URL": "synthetic", "OTHER": False})

    def test_data_and_legacy_key_mounts_have_same_conflict_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "key"
            path.write_text("synthetic-value")
            for field in ("DATA_KEYRING", "LEGACY_DATA_KEY"):
                self.assertEqual(mounted_secrets({field + "_FILE": str(path)}),
                                 {field: "synthetic-value"})
                with self.assertRaises(ConfigurationError):
                    mounted_secrets({field: "synthetic-value", field + "_FILE": str(path)})
