"""HMAC signatures for demo verification records."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from demo.config import DEMO_HMAC_KEY, DEMO_HMAC_KEY_ID


def canonical_bytes(record: dict[str, Any]) -> bytes:
    body = {k: v for k, v in record.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sign_record(record: dict[str, Any]) -> dict[str, Any]:
    digest = hmac.new(DEMO_HMAC_KEY, canonical_bytes(record), hashlib.sha256).hexdigest()
    signed = dict(record)
    signed["signature"] = {
        "algorithm": "hmac-sha256",
        "key_id": DEMO_HMAC_KEY_ID,
        "value": digest,
    }
    return signed


def verify_signature(record: dict[str, Any]) -> bool:
    sig = record.get("signature") or {}
    expected = hmac.new(DEMO_HMAC_KEY, canonical_bytes(record), hashlib.sha256).hexdigest()
    return hmac.compare_digest(str(sig.get("value") or ""), expected)


def sha256_text(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()
