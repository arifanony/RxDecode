"""Gemini key chain (FR-26): free key first, paid key automatic fallback.

Keys come from the environment only. The primary key is
``GEMINI_API_KEY`` (or ``GOOGLE_API_KEY``); the fallback key is
``GEMINI_API_KEY_FALLBACK`` (or ``GOOGLE_API_KEY_FALLBACK``). A
fallback identical to the primary is ignored. Only a limit error
(HTTP 429) or a server error (5xx) moves to the next key; an auth
error (401/403) or any other non-retryable failure never triggers
the fallback. No behaviour change when the fallback is unset.
"""
from __future__ import annotations

import os


def _env(name: str) -> str | None:
    value = os.environ.get(name)
    value = value.strip() if value else ""
    return value or None


def primary_key() -> str | None:
    return _env("GEMINI_API_KEY") or _env("GOOGLE_API_KEY")


def fallback_key() -> str | None:
    fb = _env("GEMINI_API_KEY_FALLBACK") or _env("GOOGLE_API_KEY_FALLBACK")
    pk = primary_key()
    if fb and pk and fb == pk:
        return None
    return fb


def key_chain() -> list[str]:
    """Ordered keys to try: primary, then the fallback (if distinct)."""
    keys: list[str] = []
    pk = primary_key()
    if pk:
        keys.append(pk)
    fb = fallback_key()
    if fb:
        keys.append(fb)
    return keys


def is_retryable_status(status: int) -> bool:
    """A limit error (429) or a server error (5xx) is worth retrying
    with the fallback key; anything else is not."""
    return status == 429 or 500 <= status < 600
