"""Fail on current-tree findings, printing locations/types only (never values)."""
import json
import hashlib
from pathlib import Path
import subprocess
import sys

# Reviewed historical source-digest evidence, not credentials. Pin exact bytes:
# editing this file invalidates the exemption rather than hiding new findings.
REVIEWED_MANIFESTS = {
    "backend/docs/evidence/retry-source-sha256.json": "9859520b8195fc8f30ffbd8072a4a0fdaae808f7eb2fb4d85ef8403aeb886f1e",  # pragma: allowlist secret -- SHA-256 of reviewed evidence file
}


def reviewed_finding(path, finding):
    if finding.get("type") != "Hex High Entropy String" or path not in REVIEWED_MANIFESTS:
        return False
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() == REVIEWED_MANIFESTS[path]


def main():
    try:
        scan = subprocess.run(["detect-secrets", "scan", "--all-files", "--no-verify",
                               "--exclude-files", r"(^|/)(node_modules|dist|\.git|\.venv|__pycache__)/"],
                              capture_output=True, text=True)
    except OSError:
        print("Secret scanner unavailable.", file=sys.stderr)
        return 2
    if scan.returncode:
        print("Secret scanner failed; output withheld to protect sensitive data.", file=sys.stderr)
        return 2
    try:
        results = json.loads(scan.stdout)["results"]
        count = 0
        for path, findings in sorted(results.items()):
            for finding in findings:
                if reviewed_finding(path, finding):
                    continue
                print(json.dumps({"path": path, "line": finding["line_number"],
                                  "type": finding["type"]}, ensure_ascii=True))
                count += 1
    except (ValueError, KeyError, TypeError):
        print("Invalid secret scanner report; contents withheld.", file=sys.stderr)
        return 2
    print("Secret findings: " + str(count))
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
