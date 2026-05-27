"""Partiful SDK — scrapes __NEXT_DATA__ + calls api.partiful.com (Firebase callables)."""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Any

PARTIFUL_BASE = "https://partiful.com"
PARTIFUL_API = "https://api.partiful.com"

VALID_REGIONS = {"nyc", "la", "sf", "bos", "dc", "chi", "lon", "mia", "atx"}

REGION_MAP = {r: r.upper() for r in VALID_REGIONS}
REGION_MAP.update({"nyc": "NYC", "la": "LA", "sf": "SF", "bos": "BOS", "dc": "DC", "chi": "CHI", "lon": "LON", "mia": "MIA", "atx": "ATX"})

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

_NEXT_DATA_RE = re.compile(
    r'<script\s+id=["\']__NEXT_DATA__["\'][^>]*>\s*(\{.*?\})\s*</script>',
    re.DOTALL,
)


def fetch_html(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": _UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def parse_next_data(html: str) -> dict:
    m = _NEXT_DATA_RE.search(html)
    if not m:
        raise ValueError("__NEXT_DATA__ not found in page")
    return json.loads(m.group(1))


# ---------------------------------------------------------------------------
# Slim helpers
# ---------------------------------------------------------------------------

def _slim_location(loc: dict | None) -> dict | None:
    if not loc:
        return None
    out: dict[str, Any] = {"type": loc.get("type")}
    maps = loc.get("mapsInfo") or {}
    if maps.get("name"):
        out["name"] = maps["name"]
    if maps.get("addressLines"):
        out["addressLines"] = maps["addressLines"]
    if maps.get("googleMapsUrl"):
        out["googleMapsUrl"] = maps["googleMapsUrl"]
    if maps.get("appleMapsUrl"):
        out["appleMapsUrl"] = maps["appleMapsUrl"]
    if loc.get("displayAddressLines"):
        out["displayAddressLines"] = loc["displayAddressLines"]
    return out


def _slim_image(img: dict | None) -> str | None:
    if not img:
        return None
    return img.get("url") or img.get("src")


def _slim_event(event: dict) -> dict:
    out: dict[str, Any] = {
        "id": event.get("id"),
        "title": event.get("title"),
        "startDate": event.get("startDate"),
        "endDate": event.get("endDate"),
        "timezone": event.get("timezone"),
        "status": event.get("status"),
        "isPublic": event.get("isPublic"),
    }
    if event.get("description"):
        out["description"] = event["description"]
    loc = _slim_location(event.get("locationInfo"))
    if loc:
        out["location"] = loc
    img = _slim_image(event.get("image"))
    if img:
        out["imageUrl"] = img
    for k in ("guestCount", "goingGuestCount", "interestedGuestCount", "maybeGuestCount", "attendedGuestCount", "waitlistGuestCount", "approvedGuestCount"):
        if event.get(k) is not None:
            out[k] = event[k]
    if event.get("ownerIds"):
        out["ownerIds"] = event["ownerIds"]
    return out


def _slim_host(host: dict) -> dict:
    out: dict[str, Any] = {
        "id": host.get("id"),
        "name": host.get("name"),
    }
    photo = _slim_image(host.get("photo"))
    if photo:
        out["photoUrl"] = photo
    bio = host.get("bio")
    if isinstance(bio, dict) and bio.get("value"):
        out["bio"] = bio["value"]
    elif isinstance(bio, str) and bio:
        out["bio"] = bio
    socials = host.get("socials")
    if socials:
        out["socials"] = socials
    if host.get("onPartiful") is not None:
        out["onPartiful"] = host["onPartiful"]
    return out


def _slim_tag(tag: dict) -> dict:
    return {
        k: tag[k] for k in ("id", "label", "emoji", "title") if k in tag
    }


def _slim_feed_item(item: dict) -> dict | None:
    evt = item.get("event")
    if not evt:
        return None
    return _slim_event(evt)


# ---------------------------------------------------------------------------
# Public fetch functions
# ---------------------------------------------------------------------------

def fetch_explore(region: str, timeout: int = 30) -> dict:
    region = region.lower().strip()
    if region not in VALID_REGIONS:
        raise ValueError(f"Invalid region '{region}'. Valid: {sorted(VALID_REGIONS)}")
    url = f"{PARTIFUL_BASE}/explore/{region}"
    html = fetch_html(url, timeout)
    nd = parse_next_data(html)
    props = nd.get("props", {}).get("pageProps", {})

    feed_items = [
        s for s in (
            _slim_feed_item(item)
            for item in (props.get("feedItems") or [])
        ) if s
    ]

    sections = []
    for sec in props.get("sections") or []:
        slim_sec: dict[str, Any] = {}
        if sec.get("title"):
            slim_sec["title"] = sec["title"]
        if sec.get("subtitle"):
            slim_sec["subtitle"] = sec["subtitle"]
        items = [
            s for s in (
                _slim_feed_item(item)
                for item in (sec.get("items") or [])
            ) if s
        ]
        if items:
            slim_sec["items"] = items
        if slim_sec:
            sections.append(slim_sec)

    tags = [_slim_tag(t) for t in (props.get("tags") or [])]
    region_counts = props.get("regionEventCounts") or {}

    return {
        "region": props.get("region") or region.upper(),
        "feedItems": feed_items,
        "sections": sections,
        "tags": tags,
        "regionEventCounts": region_counts,
    }


def fetch_event(event_id: str, timeout: int = 30) -> dict:
    url = f"{PARTIFUL_BASE}/e/{event_id}"
    html = fetch_html(url, timeout)
    nd = parse_next_data(html)
    props = nd.get("props", {}).get("pageProps", {})

    event = props.get("event") or {}
    hosts = [_slim_host(h) for h in (props.get("hosts") or [])]

    out = _slim_event(event)
    if hosts:
        out["hosts"] = hosts

    # Include custom sections if present
    if event.get("customSections"):
        out["customSections"] = event["customSections"]

    return out


def _call_api(func: str, data: dict, timeout: int = 30) -> dict:
    payload = json.dumps({"data": data}).encode()
    req = urllib.request.Request(
        f"{PARTIFUL_API}/{func}",
        data=payload,
        headers={
            "User-Agent": _UA,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        result = json.loads(resp.read())
    return result.get("result", result)


def fetch_events_feed(
    region: str,
    *,
    tag: str | None = None,
    cursor: str | None = None,
    limit: int = 20,
    timeout: int = 30,
) -> dict:
    region = region.lower().strip()
    if region not in VALID_REGIONS:
        raise ValueError(f"Invalid region '{region}'. Valid: {sorted(VALID_REGIONS)}")

    params: dict[str, Any] = {
        "region": REGION_MAP.get(region, region.upper()),
        "allowedFeedPresentationStyles": ["rows"],
    }
    if tag:
        params["tagId"] = tag.upper()

    paging: dict[str, Any] = {"maxResults": min(limit, 100)}
    if cursor:
        paging["cursor"] = cursor

    result = _call_api("getDiscoverFeed", {"params": params, "paging": paging}, timeout=timeout)

    raw_items = result.get("data", {}).get("items") or []
    items = [s for s in (_slim_feed_item(i) for i in raw_items) if s]
    next_cursor = (result.get("paging") or {}).get("nextCursor")

    return {
        "region": REGION_MAP.get(region, region.upper()),
        "tag": tag.upper() if tag else None,
        "items": items,
        "nextCursor": next_cursor,
        "hasMore": bool(next_cursor),
    }


def fetch_user(user_id: str, timeout: int = 30) -> dict:
    url = f"{PARTIFUL_BASE}/u/{user_id}"
    html = fetch_html(url, timeout)
    nd = parse_next_data(html)
    props = nd.get("props", {}).get("pageProps", {})

    user = props.get("user") or {}
    out: dict[str, Any] = {
        "id": user.get("id"),
        "name": user.get("name"),
    }
    photo = _slim_image(user.get("photo"))
    if photo:
        out["photoUrl"] = photo
    bio = user.get("bio")
    if isinstance(bio, dict) and bio.get("value"):
        out["bio"] = bio["value"]
    elif isinstance(bio, str) and bio:
        out["bio"] = bio
    if user.get("onPartiful") is not None:
        out["onPartiful"] = user["onPartiful"]
    if user.get("isManaged") is not None:
        out["isManaged"] = user["isManaged"]
    tags = [_slim_tag(t) for t in (user.get("_tags") or [])]
    if tags:
        out["tags"] = tags
    return out
