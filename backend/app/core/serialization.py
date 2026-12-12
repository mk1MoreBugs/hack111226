"""Deterministic serialization helpers.

The matching engine promises byte-identical output for byte-identical input.
This module provides the canonical JSON encoding used for snapshot hashes and
for the determinism tests, so every caller agrees on the same representation.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

_FLOAT_NDIGITS = 6


def _normalize(value: Any) -> Any:
    if is_dataclass(value):
        return _normalize(asdict(value))
    if isinstance(value, dict):
        return {str(key): _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return [_normalize(item) for item in sorted(value, key=repr)]
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, Decimal):
        return _normalize(float(value))
    if isinstance(value, float):
        return round(value, _FLOAT_NDIGITS)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    return value


def stable_json(value: Any) -> str:
    """JSON with sorted keys and a fixed float representation."""
    return json.dumps(_normalize(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_hex(*parts: str) -> str:
    return hashlib.sha256("".join(parts).encode("utf-8")).hexdigest()
