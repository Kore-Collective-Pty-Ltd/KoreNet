#!/usr/bin/env python3
"""Sync EventBus topic ? Teams channel catalog from canonical sources.

Merges TOPIC_CHANNEL_MAP, bus registry tiers, MCP wireup topics, and the
existing infra/teams/eventbus-channels.json catalog. Updates:
  - infra/teams/eventbus-channels.json
  - infra/teams/eventbus-channel-ids.json (eventbusTopics on matched channels)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "infra" / "teams" / "eventbus-channels.json"
CHANNEL_IDS_PATH = ROOT / "infra" / "teams" / "eventbus-channel-ids.json"
REGISTRY_PATH = ROOT / "config" / "messaging" / "korenet-bus-registry.yaml"


def _load_topic_channel_map() -> dict[str, str]:
    sys.path.insert(0, str(ROOT))
    from korenet_infrastructure.middleware.event_bus_connector import TOPIC_CHANNEL_MAP

    return dict(TOPIC_CHANNEL_MAP)


def _load_mcp_topics() -> list[str]:
    sys.path.insert(0, str(ROOT / "Scripts"))
    import provision_mcp_bus_wireup as wireup

    return list(wireup.BOND_SB_TOPICS)


def _load_registry_topics() -> list[str]:
    if not REGISTRY_PATH.exists():
        return []
    try:
        import yaml
    except ImportError:
        return []
    data = yaml.safe_load(REGISTRY_PATH.read_text(encoding="utf-8")) or {}
    topics: list[str] = []
    for tier_topics in (data.get("tiers") or {}).values():
        topics.extend(tier_topics or [])
    return topics


def _slugify(name: str) -> str:
    return name.lower().replace(" ", "-").replace("_", "-")


def _find_channel_index(channels: list[dict[str, Any]], channel_ref: str) -> int | None:
    ref = channel_ref.strip()
    ref_lower = ref.lower()
    ref_slug = _slugify(ref)
    for idx, ch in enumerate(channels):
        display = str(ch.get("displayName", "")).strip()
        slug = str(ch.get("slug", "")).strip()
        if display == ref or slug == ref or slug == ref_slug:
            return idx
        if display.lower() == ref_lower:
            return idx
    return None


def _merge_topics(existing: list[str] | None, new_topics: set[str]) -> list[str]:
    merged = list(existing or [])
    seen = {t for t in merged if t}
    for topic in sorted(new_topics):
        if topic and topic not in seen:
            merged.append(topic)
            seen.add(topic)
    return merged


def sync_catalog(dry_run: bool = False) -> dict[str, Any]:
    topic_map = _load_topic_channel_map()
    all_topics = set(topic_map.keys())
    all_topics.update(_load_mcp_topics())
    all_topics.update(_load_registry_topics())

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    channels: list[dict[str, Any]] = list(catalog.get("channels") or [])

    # topic ? channel_ref from TOPIC_CHANNEL_MAP
    topic_to_ref = dict(topic_map)

    # Also collect topics already listed on channels
    for ch in channels:
        for topic in ch.get("eventbusTopics") or []:
            if topic:
                all_topics.add(str(topic))

    updated_channels = 0
    missing_channel_refs: set[str] = set()

    for topic in sorted(all_topics):
        channel_ref = topic_to_ref.get(topic)
        if not channel_ref:
            continue
        idx = _find_channel_index(channels, channel_ref)
        if idx is None:
            missing_channel_refs.add(channel_ref)
            continue
        ch = channels[idx]
        before = set(ch.get("eventbusTopics") or [])
        after = _merge_topics(ch.get("eventbusTopics"), {topic})
        if set(after) != before:
            ch["eventbusTopics"] = after
            updated_channels += 1

    catalog["channels"] = channels
    catalog["syncedFrom"] = {
        "topicChannelMapTopics": len(topic_map),
        "uniqueTopics": len(all_topics),
        "updatedChannelEntries": updated_channels,
        "missingChannelRefs": sorted(missing_channel_refs),
    }

    channel_ids_updated = 0
    if CHANNEL_IDS_PATH.exists():
        ids_payload = json.loads(CHANNEL_IDS_PATH.read_text(encoding="utf-8"))
        id_channels: list[dict[str, Any]] = list(ids_payload.get("channels") or [])
        for ch in id_channels:
            slug = str(ch.get("slug", "")).strip()
            catalog_ch = next((c for c in channels if str(c.get("slug", "")) == slug), None)
            if not catalog_ch:
                continue
            before = set(ch.get("eventbusTopics") or [])
            after = set(catalog_ch.get("eventbusTopics") or [])
            if after != before:
                ch["eventbusTopics"] = sorted(after)
                channel_ids_updated += 1
        ids_payload["channels"] = id_channels
        if not dry_run:
            CHANNEL_IDS_PATH.write_text(
                json.dumps(ids_payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    if not dry_run:
        CATALOG_PATH.write_text(
            json.dumps(catalog, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return {
        "catalogPath": str(CATALOG_PATH),
        "channelIdsPath": str(CHANNEL_IDS_PATH),
        "topicsTotal": len(all_topics),
        "mappedTopics": len(topic_map),
        "updatedChannelEntries": updated_channels,
        "channelIdsUpdated": channel_ids_updated,
        "missingChannelRefs": sorted(missing_channel_refs),
        "dryRun": dry_run,
    }


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    result = sync_catalog(dry_run=dry_run)
    print(json.dumps(result, indent=2))
    if result["missingChannelRefs"]:
        print(
            "WARNING: topics reference channels not in catalog:",
            ", ".join(result["missingChannelRefs"]),
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
