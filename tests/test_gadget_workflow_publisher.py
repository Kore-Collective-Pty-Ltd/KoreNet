import copy

import pytest

from Scripts.ci.check_gadget_workflow_publisher import (
    EXECUTOR_BOT_ACTOR_ID,
    EXECUTOR_BOT_LOGIN,
    require_executor_publisher,
)


def publisher():
    return {
        "sender": {
            "type": "Bot",
            "login": EXECUTOR_BOT_LOGIN,
            "id": int(EXECUTOR_BOT_ACTOR_ID),
        }
    }


def test_accepts_the_existing_immutable_executor_publisher():
    require_executor_publisher(publisher(), EXECUTOR_BOT_ACTOR_ID)


@pytest.mark.parametrize(
    "field,value",
    [("type", "User"), ("login", "another-app[bot]"), ("id", 1)],
)
def test_rejects_a_different_sender(field, value):
    event = copy.deepcopy(publisher())
    event["sender"][field] = value
    with pytest.raises(ValueError, match="publisher identity"):
        require_executor_publisher(event, EXECUTOR_BOT_ACTOR_ID)


@pytest.mark.parametrize("actor_id", ["", "1"])
def test_rejects_a_different_github_actor_id(actor_id):
    with pytest.raises(ValueError, match="publisher identity"):
        require_executor_publisher(publisher(), actor_id)


@pytest.mark.parametrize("sender", [None, "invalid", {}])
def test_rejects_missing_or_malformed_sender(sender):
    with pytest.raises(ValueError, match="publisher identity"):
        require_executor_publisher({"sender": sender}, EXECUTOR_BOT_ACTOR_ID)
