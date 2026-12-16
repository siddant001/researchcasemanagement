#!/usr/bin/env python
"""Fetch the pinned front-end vendor libraries into static/vendor/.

The platform serves ALL JS/CSS from itself (no CDN at runtime, strict CSP).
These five files are vendored once — at Railway build time (wired into
railway.json) or locally via `python scripts/download_vendor.py`.

Every file has a pinned version and a SHA-256 checksum; the script refuses
to accept a download whose hash does not match.

The sourceMappingURL comments are stripped so WhiteNoise's manifest storage
does not try to resolve source-map files we do not ship.
"""
import hashlib
import re
import sys
import urllib.request
from pathlib import Path

VENDOR = Path(__file__).resolve().parent.parent / "static" / "vendor"

FILES = [
    (
        "css/bootstrap.min.css",
        "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css",
        "3c8f27e6009ccfd710a905e6dcf12d0ee3c6f2ac7da05b0572d3e0d12e736fc8",
    ),
    (
        "js/bootstrap.bundle.min.js",
        "https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js",
        "0833b2e9c3a26c258476c46266e6877fc75218625162e0460be9a3a098a61c6c",
    ),
    (
        "js/htmx.min.js",
        "https://cdn.jsdelivr.net/npm/htmx.org@1.9.12/dist/htmx.min.js",
        "449317ade7881e949510db614991e195c3a099c4c791c24dacec55f9f4a2a452",
    ),
    (
        "js/alpine-csp.min.js",
        "https://cdn.jsdelivr.net/npm/@alpinejs/csp@3.14.1/dist/cdn.min.js",
        "40f00d7aaa543eabd17c3a0f79ce2ac62e6be17caa9564527c20ec39152bb157",
    ),
    (
        "js/chart.umd.js",
        "https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.js",
        "fed6a739f8d0f0687174de6cd14745fc0fc7809144ab113d22908a26bf0d7fea",
    ),
]

STRIP_PATTERNS = [re.compile(r"//# sourceMappingURL=\S+"), re.compile(r"/\*# sourceMappingURL=[^*]*\*/")]


def strip_source_map(text: str) -> str:
    for pattern in STRIP_PATTERNS:
        text = pattern.sub("", text)
    return text


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    failures = 0
    for relative, url, expected_hash in FILES:
        target = VENDOR / relative
        if target.exists() and sha256(target.read_bytes()) == expected_hash:
            print(f"ok (cached): {relative}")
            continue
        print(f"downloading: {relative}")
        for attempt in range(1, 4):
            try:
                with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 — pinned https URL
                    payload = response.read()
                if sha256(payload) != expected_hash:
                    raise ValueError(f"checksum mismatch for {url}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(strip_source_map(payload.decode("utf-8")).encode("utf-8"))
                print(f"ok:          {relative} ({len(payload)} bytes)")
                break
            except Exception as exc:  # noqa: BLE001 — retry, then fail loudly
                if attempt == 3:
                    print(f"FAILED after {attempt} attempts: {relative}: {exc}", file=sys.stderr)
                    failures += 1
                else:
                    print(f"retry {attempt}: {exc}")
    if failures:
        print(f"{failures} file(s) failed — the app cannot be built without its vendor assets.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
