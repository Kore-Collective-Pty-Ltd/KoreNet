"""Validate GitHub-enforced publisher identity without requesting App metadata."""

from collections.abc import Mapping

EXECUTOR_BOT_LOGIN = "korenet-mcp-github[bot]"
EXECUTOR_BOT_ACTOR_ID = "289083179"


def require_executor_publisher(event: Mapping[str, object], actor_id: str) -> None:
    sender = event.get("sender")
    if (
        not isinstance(sender, Mapping)
        or sender.get("type") != "Bot"
        or sender.get("login") != EXECUTOR_BOT_LOGIN
        or str(sender.get("id")) != EXECUTOR_BOT_ACTOR_ID
        or actor_id != EXECUTOR_BOT_ACTOR_ID
    ):
        raise ValueError("Pinned executor GitHub App publisher identity required")
