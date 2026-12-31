"""Loopback-only TLS acceptance with a synthetic upstream, never the real app.

Requires nginx, openssl and (when invoked as root) setpriv. No Docker daemon or
production secrets. All generated certificates/configuration are removed.
"""
import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import tempfile
import threading
import time

from render_tls_config import render


def port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nginx-bin", default="nginx")
    parser.add_argument("--tls-only", action="store_true",
                        help="verify TLS only; do not count process identity as accepted")
    args = parser.parse_args()
    seen = []

    class Stub(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(dict(self.headers))
            data = b'{"code":0,"data":{"status":"synthetic"}}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    stub = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    thread = threading.Thread(target=stub.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix="aiwms_tls_test_", dir="/tmp") as directory:
            root = Path(directory)
            uid = 10001 if os.geteuid() == 0 and not args.tls_only else os.geteuid()
            gid = 10001 if os.geteuid() == 0 and not args.tls_only else os.getegid()
            if uid == 0 and not args.tls_only:
                raise RuntimeError("non-root test identity unavailable")
            os.chmod(root, 0o700)
            certificate, key = root / "certificate.pem", root / "private.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                            "-subj", "/CN=app.example.test", "-addext", "subjectAltName=DNS:app.example.test",
                            "-keyout", str(key), "-out", str(certificate)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
            os.chmod(key, 0o600)
            (root / "mime.types").write_text("types { text/html html; }\n")
            (root / "index.html").write_text("synthetic frontend")
            http_port, https_port = port(), port()
            content = render("app.example.test", https_port).replace("/tmp/", str(root) + "/")
            if args.tls_only and os.geteuid() == 0:
                # Some sandboxes expose UID 0 without SETUID/CHOWN. This mode
                # tests TLS only and explicitly excludes identity acceptance.
                content = "user root;\n" + content
            # Isolated paths/ports and a loopback stub are the only substitutions.
            content = content.replace("worker_processes auto;", "worker_processes 1;")
            content = content.replace("listen 8080", f"listen 127.0.0.1:{http_port}")
            content = content.replace("listen 8443", f"listen 127.0.0.1:{https_port}")
            content = content.replace("/etc/nginx/mime.types", str(root / "mime.types"))
            content = content.replace("/run/secrets/tls_certificate", str(certificate))
            content = content.replace("/run/secrets/tls_private_key", str(key))
            content = content.replace("/usr/share/nginx/html", str(root))
            content = content.replace("http://backend:8181", f"http://127.0.0.1:{stub.server_port}")
            config = root / "nginx.conf"
            config.write_text(content)
            if uid != os.geteuid():
                os.chown(root, uid, gid)
                for child in root.iterdir():
                    os.chown(child, uid, gid)
            prefix = ["setpriv", f"--reuid={uid}", f"--regid={gid}", "--clear-groups", "--no-new-privs"] if uid != os.geteuid() else []
            command = prefix + [args.nginx_bin, "-c", str(config), "-p", str(root), "-g", "daemon off;"]
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            marker = secrets.token_hex(16)
            try:
                for _ in range(100):
                    if process.poll() is not None:
                        raise RuntimeError("isolated nginx startup failed")
                    try:
                        with socket.create_connection(("127.0.0.1", http_port), timeout=0.1):
                            break
                    except OSError:
                        time.sleep(0.05)
                else:
                    raise RuntimeError("isolated nginx readiness timed out")
                status = Path(f"/proc/{process.pid}/status").read_text()
                assert [int(v) for v in next(line for line in status.splitlines() if line.startswith("Uid:")).split()[1:]] == [uid] * 4
                connection = http.client.HTTPConnection("127.0.0.1", http_port, timeout=3)
                connection.request("GET", "/api/health", headers={"Host":"app.example.test", "X-Forwarded-Host":"untrusted.invalid"})
                response = connection.getresponse()
                assert response.status == 308
                assert response.getheader("Location") == f"https://app.example.test:{https_port}/api/health"
                response.read()
                connection.close()
                for version in (ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_3):
                    context = ssl.create_default_context(cafile=str(certificate))
                    context.minimum_version = context.maximum_version = version
                    with socket.create_connection(("127.0.0.1", https_port), timeout=3) as transport:
                        with context.wrap_socket(transport, server_hostname="app.example.test") as secured:
                            secured.sendall(("GET /api/health HTTP/1.1\r\nHost: app.example.test\r\nConnection: close\r\n"
                                             f"Forwarded: {marker}\r\nX-Forwarded-For: {marker}\r\n"
                                             f"X-Forwarded-Proto: {marker}\r\nX-Forwarded-Host: {marker}\r\n\r\n").encode())
                            response = http.client.HTTPResponse(secured)
                            response.begin()
                            assert response.status == 200
                            assert json.loads(response.read())["data"]["status"] == "synthetic"
                            assert response.getheader("Strict-Transport-Security") == "max-age=31536000"
                for headers in seen:
                    assert headers["Host"] == "app.example.test"
                    assert marker not in str(headers)
                context = ssl.create_default_context(cafile=str(certificate))
                for path, expected in (("/", 200), ("/docs", 404), ("/redoc", 404), ("/openapi.json", 404)):
                    with socket.create_connection(("127.0.0.1", https_port), timeout=3) as transport:
                        with context.wrap_socket(transport, server_hostname="app.example.test") as secured:
                            secured.sendall(f"GET {path} HTTP/1.1\r\nHost: app.example.test\r\nConnection: close\r\n\r\n".encode())
                            response = http.client.HTTPResponse(secured)
                            response.begin()
                            assert response.status == expected
                            body = response.read()
                            if path == "/":
                                assert body == b"synthetic frontend"
                with socket.create_connection(("127.0.0.1", https_port), timeout=3) as transport:
                    with context.wrap_socket(transport, server_hostname="app.example.test") as secured:
                        secured.sendall(b"GET /api/health HTTP/1.1\r\nHost: untrusted.invalid\r\nConnection: close\r\n\r\n")
                        try:
                            response = http.client.HTTPResponse(secured)
                            response.begin()
                            raise AssertionError("unknown HTTPS Host accepted")
                        except http.client.RemoteDisconnected:
                            pass
                try:
                    with socket.create_connection(("127.0.0.1", https_port), timeout=3) as transport:
                        with context.wrap_socket(transport, server_hostname="untrusted.invalid"):
                            raise AssertionError("unknown SNI accepted")
                except ssl.SSLError:
                    pass
                connection = http.client.HTTPConnection("127.0.0.1", http_port, timeout=3)
                try:
                    connection.request("GET", "/", headers={"Host":"untrusted.invalid"})
                    connection.getresponse()
                    raise AssertionError("unknown Host accepted")
                except http.client.RemoteDisconnected:
                    pass
                finally:
                    connection.close()
                print("PASS: TLS 1.2/1.3, canonical HTTP redirect, HSTS, unknown HTTP/HTTPS Host and SNI rejection, forwarded header stripping, static page and closed docs")
                print("UNVERIFIED: non-root identity (--tls-only)" if args.tls_only else "PASS: proxy UID nonzero")
            finally:
                process.terminate()
                try:
                    stdout, stderr = process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    stdout, stderr = process.communicate(timeout=5)
                assert marker.encode() not in stdout + stderr
    finally:
        stub.shutdown()
        stub.server_close()
        thread.join(timeout=3)


if __name__ == "__main__":
    main()
