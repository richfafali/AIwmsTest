"""Validate ingress rendering inputs; actual TLS acceptance is a separate test."""
import importlib.util
from pathlib import Path
import unittest

script = Path(__file__).resolve().parents[2] / "scripts/render_tls_config.py"
spec = importlib.util.spec_from_file_location("render_tls_config", script)
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


class TLSConfigurationTests(unittest.TestCase):
    def test_hostname_and_port_injection_rejected(self):
        for value in ("", "localhost", "127.0.0.1", "*.example.test", "https://app.example.test",
                      "app.example.test:443", "app.example.test;return 200;", "app.example.test\n", "a..test", "-a.example.test"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                renderer.render(value)
        for value in (0, 65536, "443", True):
            with self.subTest(port=value), self.assertRaises(ValueError):
                renderer.render("app.example.test", value)

    def test_canonical_redirect_and_proxy_headers(self):
        normal = renderer.render("app.example.test")
        alternate = renderer.render("app.example.test", 18443)
        self.assertIn("return 308 https://app.example.test$request_uri;", normal)
        self.assertIn("return 308 https://app.example.test:18443$request_uri;", alternate)
        self.assertNotIn("__HOST__", normal)
        self.assertNotIn("$host", normal)
        self.assertIn("ssl_reject_handshake on;", normal)
        for name in ("Forwarded", "X-Forwarded-Proto", "X-Forwarded-For", "X-Forwarded-Host"):
            self.assertIn('proxy_set_header ' + name + ' "";', normal)
