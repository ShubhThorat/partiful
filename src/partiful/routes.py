"""WSGI helpers: Partiful as ``/api/partiful/*`` (read-only, scrapes __NEXT_DATA__)."""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs

from .sdk import fetch_explore, fetch_event, fetch_user, fetch_events_feed, VALID_REGIONS


def _parse_qs(environ) -> dict[str, list[str]]:
    return parse_qs(environ.get("QUERY_STRING") or "", keep_blank_values=False)


def _first(qs: dict[str, list[str]], key: str, default: str | None = None) -> str | None:
    v = qs.get(key)
    if not v:
        return default
    return v[0] if v[0] else default


def _int(
    qs: dict[str, list[str]],
    key: str,
    default: int,
    *,
    min_v: int = 1,
    max_v: int = 120,
) -> int:
    raw = _first(qs, key)
    if raw is None:
        return default
    try:
        n = int(raw)
    except ValueError:
        return default
    return max(min_v, min(max_v, n))


def _timeout(qs: dict[str, list[str]]) -> int:
    return _int(qs, "timeout", 30, min_v=5, max_v=120)


def dispatch_partiful(method: str, path: str, environ) -> tuple[str, dict]:
    """Handle any path under ``/api/partiful``. Returns (HTTP status line, JSON body dict)."""
    rest = path[len("/api/partiful"):].strip("/")
    parts = [p for p in rest.split("/") if p]
    qs = _parse_qs(environ)
    timeout = _timeout(qs)

    if method != "GET":
        return ("405 Method Not Allowed", {"error": "only GET is supported for /api/partiful"})

    if not parts:
        return (
            "400 Bad Request",
            {
                "error": "missing subpath",
                "hint": "try /api/partiful/explore/{region}, /api/partiful/event?id=..., /api/partiful/user?id=...",
                "valid_regions": sorted(VALID_REGIONS),
            },
        )

    try:
        if parts[0] == "explore" and len(parts) == 2:
            region = parts[1].lower()
            if region not in VALID_REGIONS:
                return (
                    "400 Bad Request",
                    {"error": f"invalid region '{region}'", "valid_regions": sorted(VALID_REGIONS)},
                )
            data = fetch_explore(region, timeout=timeout)
            return ("200 OK", {"data": data})

        if parts[0] == "explore" and len(parts) == 1:
            return (
                "400 Bad Request",
                {
                    "error": "missing region",
                    "hint": "/api/partiful/explore/{region}",
                    "valid_regions": sorted(VALID_REGIONS),
                },
            )

        if parts[0] == "event" and len(parts) == 1:
            event_id = _first(qs, "id") or ""
            if not event_id:
                return (
                    "400 Bad Request",
                    {"error": "pass id= (event id)", "example": "/api/partiful/event?id=abc123"},
                )
            data = fetch_event(event_id, timeout=timeout)
            return ("200 OK", {"data": data})

        if parts[0] == "events" and len(parts) == 2 and parts[1] == "feed":
            region = _first(qs, "region") or ""
            if not region:
                return (
                    "400 Bad Request",
                    {"error": "pass region=", "valid_regions": sorted(VALID_REGIONS), "example": "/api/partiful/events/feed?region=nyc"},
                )
            tag = (_first(qs, "tag") or "").strip() or None
            cursor = _first(qs, "cursor") or None
            limit = _int(qs, "limit", 20, min_v=1, max_v=100)
            data = fetch_events_feed(region, tag=tag, cursor=cursor, limit=limit, timeout=timeout)
            return ("200 OK", {"data": data})

        if parts[0] == "user" and len(parts) == 1:
            user_id = _first(qs, "id") or ""
            if not user_id:
                return (
                    "400 Bad Request",
                    {"error": "pass id= (user id)", "example": "/api/partiful/user?id=abc123"},
                )
            data = fetch_user(user_id, timeout=timeout)
            return ("200 OK", {"data": data})

    except HTTPError as e:
        return (
            "502 Bad Gateway",
            {"error": "partiful HTTP error", "upstream_status": e.code, "reason": e.reason},
        )
    except URLError as e:
        return ("502 Bad Gateway", {"error": "partiful network error", "reason": str(e.reason)})
    except (ValueError, json.JSONDecodeError) as e:
        return ("502 Bad Gateway", {"error": "partiful response parse error", "detail": str(e)})

    return ("404 Not Found", {"error": "unknown /api/partiful path"})
