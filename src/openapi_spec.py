"""OpenAPI 3.0 spec for partiful.shubhthorat.com"""

from __future__ import annotations


def build_openapi_spec() -> dict:
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Partiful API",
            "version": "1.0.0",
            "description": (
                "Read-only proxy for Partiful event discovery.\n\n"
                "Browse city explore feeds, fetch event details, and look up "
                "organizer profiles — all as structured JSON suitable for MCP tool calls.\n\n"
                "No authentication required."
            ),
        },
        "servers": [{"url": "https://partiful.shubhthorat.com"}],
        "paths": {
            "/api/health": {
                "get": {
                    "summary": "Health check",
                    "operationId": "health",
                    "tags": ["Meta"],
                    "responses": {
                        "200": {
                            "description": "Service is up",
                            "content": {"application/json": {"example": {"status": "ok", "service": "partiful"}}},
                        },
                    },
                }
            },
            "/api/partiful/explore/{region}": {
                "get": {
                    "summary": "Explore events by city region",
                    "description": (
                        "Scrapes partiful.com/explore/{region} and returns curated events, "
                        "sections, tags, and regional event counts."
                    ),
                    "operationId": "partifulExplore",
                    "tags": ["Partiful"],
                    "parameters": [
                        {
                            "name": "region",
                            "in": "path",
                            "required": True,
                            "schema": {
                                "type": "string",
                                "enum": ["nyc", "la", "sf", "bos", "dc", "chi", "lon", "mia", "atx"],
                            },
                            "description": "City slug",
                        },
                        {"name": "timeout", "in": "query", "schema": {"type": "integer", "minimum": 5, "maximum": 120}},
                    ],
                    "responses": {"200": {"description": "Explore feed with events, sections, and tags"}},
                }
            },
            "/api/partiful/event": {
                "get": {
                    "summary": "Event detail",
                    "description": "Fetches full event detail including hosts, location, and guest counts.",
                    "operationId": "partifulEvent",
                    "tags": ["Partiful"],
                    "parameters": [
                        {
                            "name": "id",
                            "in": "query",
                            "required": True,
                            "schema": {"type": "string"},
                            "description": "Partiful event id (from partiful.com/e/{id})",
                        },
                        {"name": "timeout", "in": "query", "schema": {"type": "integer", "minimum": 5, "maximum": 120}},
                    ],
                    "responses": {"200": {"description": "Full event detail with hosts"}},
                }
            },
            "/api/partiful/user": {
                "get": {
                    "summary": "User profile",
                    "description": "Fetches a Partiful user's public profile.",
                    "operationId": "partifulUser",
                    "tags": ["Partiful"],
                    "parameters": [
                        {
                            "name": "id",
                            "in": "query",
                            "required": True,
                            "schema": {"type": "string"},
                            "description": "Partiful user id (from partiful.com/u/{id})",
                        },
                        {"name": "timeout", "in": "query", "schema": {"type": "integer", "minimum": 5, "maximum": 120}},
                    ],
                    "responses": {"200": {"description": "User profile"}},
                }
            },
        },
        "tags": [
            {"name": "Partiful", "description": "Event discovery via partiful.com"},
            {"name": "Meta", "description": "Service health"},
        ],
    }
