"""Tool 4: current_date — Returns current ISO date and weekday."""

from __future__ import annotations

from datetime import datetime, timezone


def run_current_date() -> str:
    """Return the current UTC date in ISO-8601 format."""
    now = datetime.now(timezone.utc)
    return f"Current UTC Date: {now.strftime('%Y-%m-%d')} ({now.strftime('%A')})"
