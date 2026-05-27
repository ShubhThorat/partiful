"""MCP Streamable HTTP transport (2025-03-26) for the Partiful API."""

from __future__ import annotations

import json
from io import BytesIO
from urllib.parse import urlencode

from .partiful.routes import dispatch_partiful

PROTOCOL_VERSION = "2025-03-26"
SERVER_NAME = "partiful"
SERVER_VERSION = "1.0.0"

TOOLS = [
    {
        "name": "explore",
        "description": (
            "Fetch the Partiful explore page for a city region: curated events, "
            "sections, tags, and event counts across all regions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "region": {
                    "type": "string",
                    "description": "City slug: nyc, la, sf, bos, dc, chi, lon, mia, atx",
                    "enum": ["nyc", "la", "sf", "bos", "dc", "chi", "lon", "mia", "atx"],
                },
                "timeout": {"type": "integer", "minimum": 5, "maximum": 120},
            },
            "required": ["region"],
        },
    },
    {
        "name": "events_feed",
        "description": (
            "Fetch paginated events for a city region via Partiful's API. "
            "Supports tag filtering (MUSIC, ARTS, FITNESS, FOOD, COMMUNITY) and cursor pagination."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "region": {
                    "type": "string",
                    "description": "City slug: nyc, la, sf, bos, dc, chi, lon, mia, atx",
                    "enum": ["nyc", "la", "sf", "bos", "dc", "chi", "lon", "mia", "atx"],
                },
                "tag": {
                    "type": "string",
                    "description": "Filter by tag: MUSIC, ARTS, FITNESS, FOOD, COMMUNITY (optional)",
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "description": "Max results (default 20)"},
                "cursor": {"type": "string", "description": "Pagination cursor from previous response"},
                "timeout": {"type": "integer", "minimum": 5, "maximum": 120},
            },
            "required": ["region"],
        },
    },
    {
        "name": "event",
        "description": "Fetch full detail for a Partiful event by its id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Partiful event id (from the URL: partiful.com/e/{id})"},
                "timeout": {"type": "integer", "minimum": 5, "maximum": 120},
            },
            "required": ["id"],
        },
    },
    {
        "name": "user",
        "description": "Fetch a Partiful user profile by their id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Partiful user id (from the URL: partiful.com/u/{id})"},
                "timeout": {"type": "integer", "minimum": 5, "maximum": 120},
            },
            "required": ["id"],
        },
    },
]


def _call_tool(name: str, args: dict) -> dict:
    timeout = args.get("timeout", 30)

    if name == "events_feed":
        region = args.get("region", "")
        path = f"/api/partiful/events/feed"
        params: dict = {"region": region, "timeout": timeout}
        if args.get("tag"):
            params["tag"] = args["tag"]
        if args.get("limit"):
            params["limit"] = args["limit"]
        if args.get("cursor"):
            params["cursor"] = args["cursor"]
        qs = urlencode(params)
    elif name == "explore":
        region = args.get("region", "")
        path = f"/api/partiful/explore/{region}"
        qs = urlencode({"timeout": timeout})
    elif name == "event":
        path = "/api/partiful/event"
        qs = urlencode({"id": args.get("id", ""), "timeout": timeout})
    elif name == "user":
        path = "/api/partiful/user"
        qs = urlencode({"id": args.get("id", ""), "timeout": timeout})
    else:
        return {"error": f"unknown tool: {name}"}

    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": qs,
        "wsgi.input": BytesIO(b""),
    }
    _status, body = dispatch_partiful("GET", path, environ)
    return body


def handle_mcp(body_bytes: bytes) -> tuple[int, dict | None]:
    """Process a JSON-RPC MCP request. Returns (http_status, body_or_None)."""
    try:
        msg = json.loads(body_bytes)
    except (json.JSONDecodeError, ValueError):
        return (400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})

    msg_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if msg_id is None:
        return (202, None)

    if method == "initialize":
        return (200, {
            "jsonrpc": "2.0", "id": msg_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        })

    if method == "ping":
        return (200, {"jsonrpc": "2.0", "id": msg_id, "result": {}})

    if method == "tools/list":
        return (200, {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}})

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}
        result = _call_tool(tool_name, arguments)
        return (200, {
            "jsonrpc": "2.0", "id": msg_id,
            "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}]},
        })

    return (200, {
        "jsonrpc": "2.0", "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    })
