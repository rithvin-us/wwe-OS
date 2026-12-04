"""Standalone, pure format validators — reusable independently of any one
rule evaluation. See design §2b:
docs/superpowers/specs/2026-07-25-rules-engine-design.md
"""

from __future__ import annotations

import re

_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def validate_gst_number(value: str) -> bool:
    """True for a well-formed 15-character GSTIN, or an empty value —
    absence is not a format error; callers decide what absence means."""
    if not value:
        return True
    return bool(_GSTIN_RE.match(value))


def compute_gst_check_digit(gstin_prefix14: str) -> str:
    """Compute the 15th GSTIN check character using the base-36 mod-36 algorithm."""
    total = 0
    for idx, ch in enumerate(gstin_prefix14.upper()):
        factor = 1 if idx % 2 == 0 else 2
        product = _GSTIN_CHARS.index(ch) * factor
        total += (product // 36) + (product % 36)
    remainder = total % 36
    return _GSTIN_CHARS[(36 - remainder) % 36]


def validate_gst_checksum(value: str) -> bool:
    """True when `value` is blank or has both valid GSTIN format and valid 15th check digit."""
    if not value:
        return True
    if not validate_gst_number(value):
        return False
    return value[14] == compute_gst_check_digit(value[:14])
