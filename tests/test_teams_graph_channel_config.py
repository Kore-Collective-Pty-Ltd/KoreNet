import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHANNEL_ID = re.compile(r"^19:[A-Za-z0-9_-]+@thread\.tacv2$")


def _graph_channels() -> list[str]:
    document = yaml.safe_load(
        (ROOT / "deploy/k8s/configmaps/mcp-graph-config.yaml").read_text(
            encoding="utf-8"
        )
    )
    data = document["data"]
    channels = [value.strip() for value in data["TEAMS_CHANNEL_IDS"].split(",")]
    assert data["TEAMS_CHANNEL_ID"] == channels[0]
    return channels


def _responder_routes() -> dict[str, dict[str, str]]:
    document = list(
        yaml.safe_load_all(
            (ROOT / "services/teams-inbound-responder/k8s/deployment.yaml").read_text(
                encoding="utf-8"
            )
        )
    )[0]
    environment = document["spec"]["template"]["spec"]["containers"][0]["env"]
    value = next(
        item["value"] for item in environment if item["name"] == "CHANNEL_ROUTES"
    )
    return json.loads(value)


def test_graph_subscriptions_cover_every_responder_route() -> None:
    channels = _graph_channels()
    routes = _responder_routes()

    assert len(channels) == 7
    assert len(channels) == len(set(channels))
    assert all(CHANNEL_ID.fullmatch(channel) for channel in channels)
    assert set(channels) == set(routes)


def test_only_ask_benjii_is_ai_reply() -> None:
    routes = _responder_routes()
    ai_routes = [route for route in routes.values() if route["mode"] == "ai-reply"]

    assert ai_routes == [{"mode": "ai-reply", "label": "Ask Benjii"}]
    assert all(
        route.get("desk") for route in routes.values() if route["mode"] == "crm-desk"
    )
