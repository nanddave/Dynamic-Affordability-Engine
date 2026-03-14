from __future__ import annotations

import hashlib
import hmac
from collections.abc import Mapping


def verify_signature(
    *,
    payload: bytes,
    headers: Mapping[str, str],
    secret: str,
    header_name: str = "x-verify",
) -> bool:
    normalized_headers = {key.lower(): value for key, value in headers.items()}
    received = normalized_headers.get(header_name.lower())
    if not received:
        return False

    digest = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    candidates = {digest, f"sha256={digest}"}
    return any(hmac.compare_digest(received, candidate) for candidate in candidates)
