"""Caller-delegated, bounded Microsoft Graph reads for the Entra edge.

No app-only fallback, arbitrary URL, caller-supplied token, or write operation.
Each request gets its own OBO token; no shared user token cache.
"""

import re
from urllib.parse import quote

GRAPH = "https://graph.microsoft.com/v1.0"
ENTITIES = {"driveItem", "listItem", "site", "message", "chatMessage", "event"}


def identifier(args, key, default=None):
    value = args.get(key, default)
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[A-Za-z0-9._~:@,=+|-]{1,512}", value)
        or ".." in value
    ):
        raise ValueError("Invalid resource identifier")
    return quote(value, safe="")


def bounded_int(args, key, default, low, high):
    value = args.get(key, default)
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid result limit")
    return value


def query_text(args, key="query", default=None):
    value = args.get(key, default)
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError("Invalid query")
    if default is None and not value.strip():
        raise ValueError("Empty query")
    return value


def graph_request(tool, args, oid):
    """Return a fixed Graph method, relative path, query params, and body."""
    if not isinstance(args, dict) or not oid:
        raise ValueError("Missing delegated subject or arguments")
    if "userId" in args and str(args["userId"]).lower() not in ("me", oid.lower()):
        raise ValueError("Cross-user selector denied")
    top = bounded_int(args, "top", 20, 1, 50)
    if tool == "m365.teams_list":
        return "GET", "/me/joinedTeams", {}, None
    team_suffixes = {
        "m365.teams_get": "",
        "m365.teams_channels": "/channels",
        "m365.teams_members": "/members",
    }
    if tool in team_suffixes:
        path = "/teams/" + identifier(args, "teamId") + team_suffixes[tool]
        return "GET", path, {}, None
    if tool == "m365.teams_channel_messages":
        team = identifier(args, "teamId")
        channel = identifier(args, "channelId")
        path = f"/teams/{team}/channels/{channel}/messages"
        return "GET", path, {"$top": top}, None
    if tool == "m365.onedrive_drive":
        return "GET", "/me/drive", {}, None
    if tool == "m365.onedrive_recent":
        return "GET", "/me/drive/recent", {}, None
    if tool in ("m365.onedrive_children", "m365.onedrive_item", "m365.onedrive_search"):
        drive = identifier(args, "driveId")
        base = f"/drives/{drive}"
        if tool == "m365.onedrive_search":
            query = quote(query_text(args).replace("'", "''"), safe="")
            return "GET", f"{base}/root/search(q='{query}')", {}, None
        item = identifier(args, "itemId", "root" if tool.endswith("children") else None)
        path = f"{base}/items/{item}"
        if tool.endswith("children"):
            return "GET", path + "/children", {"$top": top}, None
        return "GET", path, {}, None
    if tool == "m365.sharepoint_sites":
        return "GET", "/sites", {"search": query_text(args, "search", "")}, None
    site_suffixes = {
        "m365.sharepoint_site": "",
        "m365.sharepoint_drives": "/drives",
        "m365.sharepoint_lists": "/lists",
    }
    if tool in site_suffixes:
        path = "/sites/" + identifier(args, "siteId") + site_suffixes[tool]
        return "GET", path, {}, None
    insight_suffixes = {
        "m365.copilot_used": "used",
        "m365.copilot_trending": "trending",
        "m365.copilot_shared": "shared",
    }
    if tool in insight_suffixes:
        return "GET", "/me/insights/" + insight_suffixes[tool], {"$top": top}, None
    if tool in ("m365.teams_search", "m365.sharepoint_search", "m365.copilot_search"):
        if tool == "m365.teams_search":
            entities = ["chatMessage"]
        elif tool == "m365.sharepoint_search":
            entities = ["driveItem", "listItem", "site"]
        else:
            entities = args.get("entityTypes", ["driveItem", "message", "chatMessage"])
            if (
                not isinstance(entities, list)
                or not entities
                or any(not isinstance(e, str) or e not in ENTITIES for e in entities)
            ):
                raise ValueError("Invalid search entity")
        size = bounded_int(args, "size", 20, 1, 50)
        offset = bounded_int(args, "from", 0, 0, 1000)
        body = {
            "requests": [
                {
                    "entityTypes": entities,
                    "query": {"queryString": query_text(args)},
                    "size": size,
                    "from": offset,
                }
            ]
        }
        return "POST", "/search/query", {}, body
    raise ValueError("Unknown delegated tool")


def redact_links(value):
    """Do not expose preauthenticated download URLs or opaque pagination tokens."""
    if isinstance(value, dict):
        return {
            key: redact_links(item)
            for key, item in value.items()
            if key.lower()
            not in {
                "@microsoft.graph.downloadurl",
                "@odata.nextlink",
                "@odata.deltalink",
            }
        }
    if isinstance(value, list):
        return [redact_links(item) for item in value]
    return value
