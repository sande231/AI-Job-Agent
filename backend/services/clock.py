"""
The app's clock (Phase 4C): every freshness time - when a posting was
received, when a search ran, "now" when availability is worked out -
comes from utc_now(), called through this module (clock.utc_now()), so
tests can set a fixed time. Always an aware UTC datetime.
"""

from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


def utc_iso(moment=None):
    """UTC ISO text with a Z and whole seconds, e.g. 2026-12-20T15:00:00Z."""
    moment = moment or utc_now()
    return moment.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
