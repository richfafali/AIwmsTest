import logging
import unittest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from app.core.errors import install_error_handlers
from app.schemas.common import fail

MARKER = "synthetic-password-token-personal-marker"


class ErrorContractTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        install_error_handlers(app)

        @app.get("/exception")
        def exception():
            raise RuntimeError(MARKER)

        @app.get("/http-error")
        def http_error():
            raise HTTPException(403, detail=MARKER, headers={"Private": MARKER})

        @app.get("/validate")
        def validate(value: int):
            return value

        @app.get("/legacy")
        def legacy():
            return fail(MARKER, 502, {"password": MARKER})

        @app.get("/unauthorized")
        def unauthorized():
            return fail(MARKER, 401)

        @app.get("/ok")
        def ok():
            return {"code": 0, "data": "ok"}

        self.client = TestClient(app)

    def assert_safe_error(self, response, status):
        self.assertEqual(response.status_code, status)
        self.assertNotIn(MARKER, response.text + str(response.headers))
        data = response.json()
        expected_codes = {401: 1002, 403: 1003, 404: 1004, 422: 1006, 500: 2000, 502: 2001}
        self.assertEqual(data["code"], expected_codes[status])
        self.assertIsNone(data["data"])
        self.assertRegex(data["trace_id"], r"^[0-9a-f]{32}$")
        self.assertEqual(data["trace_id"], response.headers["x-trace-id"])

    def test_unhandled_exception_response_and_log(self):
        with self.assertLogs("aiwms.security", logging.ERROR) as captured:
            response = self.client.get("/exception", headers={"X-Trace-ID": MARKER})
        self.assert_safe_error(response, 500)
        self.assertNotIn(MARKER, str(captured.output))
        self.assertIn(response.json()["trace_id"], str(captured.output))

    def test_http_validation_legacy_and_not_found(self):
        for path, status in (("/http-error", 403), ("/validate?value=" + MARKER, 422),
                             ("/legacy", 502), ("/missing", 404), ("/unauthorized", 401)):
            with self.subTest(path=path):
                self.assert_safe_error(self.client.get(path), status)
        self.assertEqual(self.client.get("/unauthorized").headers["www-authenticate"], "Bearer")

    def test_trace_generated_per_request_and_success_preserved(self):
        first = self.client.get("/ok")
        second = self.client.get("/ok", headers={"X-Trace-ID": first.headers["x-trace-id"]})
        self.assertEqual(first.json(), {"code": 0, "data": "ok"})
        self.assertNotEqual(first.headers["x-trace-id"], second.headers["x-trace-id"])
