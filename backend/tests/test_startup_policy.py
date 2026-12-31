import json
import secrets
import unittest
from types import SimpleNamespace
from app.startup_policy import ConfigurationError, validate_settings
from cryptography.fernet import Fernet


class StartupPolicyTests(unittest.TestCase):
    def config(self, **changes):
        values = dict(APP_ENV="development", DB_URL="sqlite:///synthetic_test.db",
                      SECRET_KEY=secrets.token_urlsafe(48),
                      CORS_ORIGINS=json.dumps(["http://localhost:5151"]),
                      AUTO_INIT=False, SCHEDULER_ENABLED=False)
        values.update(DATA_KEYRING=json.dumps({"synthetic": Fernet.generate_key().decode()}),
                      DATA_ACTIVE_KID="synthetic")
        values.update(changes)
        return SimpleNamespace(**values)

    def test_development_and_test_explicit_configuration(self):
        for environment in ("development", "test"):
            self.assertEqual(validate_settings(self.config(APP_ENV=environment)),
                             ["http://localhost:5151"])

    def test_missing_and_invalid_settings_do_not_echo_values(self):
        marker = "synthetic-sensitive-marker"
        for changes in ({"APP_ENV": ""}, {"DB_URL": ""}, {"SECRET_KEY": marker},
                        {"CORS_ORIGINS": marker}):
            with self.subTest(fields=list(changes)):
                with self.assertRaises(ConfigurationError) as caught:
                    validate_settings(self.config(**changes))
                self.assertNotIn(marker, str(caught.exception))

    def test_cors_rejects_malformed_and_credential_origins(self):
        for origins in ([], [None], [123], [{}], "https://example.test", ["*"], ["https://*.example.test"],
                        ["https://user:pass@example.test"], ["https://example.test/path"], # pragma: allowlist secret -- synthetic negative-test fixture
                        ["https://example.test:bad"], ["https://example.test:0"],
                        ["https://example.test:99999"], ["https://exa mple.test"],
                        ["https://example.test?key=value"]):
            with self.subTest(origins=origins), self.assertRaises(ConfigurationError):
                validate_settings(self.config(CORS_ORIGINS=json.dumps(origins)))

    def test_production_requires_https_non_root_and_no_initialization(self):
        config = self.config(APP_ENV="production", DB_URL="mysql+pymysql://runtime:synthetic-only@db/synthetic_test", # pragma: allowlist secret -- synthetic negative-test fixture
                             CORS_ORIGINS='["https://app.example.test"]')
        self.assertEqual(validate_settings(config), ["https://app.example.test"])
        for field, value in (("AUTO_INIT", True), ("DB_URL", "sqlite:///synthetic_test.db"),
                             ("DB_URL", "mysql+pymysql://root:synthetic@db/test"), # pragma: allowlist secret -- synthetic negative-test fixture
                             ("CORS_ORIGINS", '["http://app.example.test"]')):
            changed = SimpleNamespace(**vars(config))
            setattr(changed, field, value)
            with self.subTest(field=field), self.assertRaises(ConfigurationError):
                validate_settings(changed)

    def test_test_scheduler_rejected(self):
        with self.assertRaises(ConfigurationError):
            validate_settings(self.config(APP_ENV="test", SCHEDULER_ENABLED=True))
        with self.assertRaises(ConfigurationError):
            validate_settings(self.config(APP_ENV="test", AUTO_INIT=True))


if __name__ == "__main__":
    unittest.main()
