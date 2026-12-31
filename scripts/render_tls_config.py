"""Render only validated non-secret ingress settings to a new file."""
import argparse
from pathlib import Path
import re


def render(hostname, https_port=443):
    # A DNS name only: no IP literals, scheme, port, wildcard, newline or nginx syntax.
    if not isinstance(hostname, str) or len(hostname) > 253 or not re.fullmatch(
        r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?", hostname
    ):
        raise ValueError("invalid TLS hostname")
    if not isinstance(https_port, int) or isinstance(https_port, bool) or not 1 <= https_port <= 65535:
        raise ValueError("invalid HTTPS port")
    template = Path(__file__).resolve().parents[1] / "deploy/nginx.conf.template"
    return template.read_text().replace("__HOST__", hostname).replace(
        "__HTTPS_PORT_SUFFIX__", "" if https_port == 443 else ":" + str(https_port))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hostname", required=True)
    parser.add_argument("--https-port", type=int, default=443)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        content = render(args.hostname, args.https_port)
        # Never overwrite a previously reviewed deployment configuration.
        with args.output.open("x") as target:
            target.write(content)
    except (ValueError, OSError):
        parser.exit(1, "TLS configuration rejected or output unavailable\n")


if __name__ == "__main__":
    main()
