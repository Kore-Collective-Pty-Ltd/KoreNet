from __future__ import annotations

import operational_fanout


class _Context:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self.value

    def __exit__(self, *_args):
        return False


class _Credential:
    def close(self):
        return None


class _Sender:
    def __init__(self, messages):
        self.messages = messages

    def send_messages(self, message):
        self.messages.append(message)


class _Client:
    def __init__(self, topics, messages):
        self.topics = topics
        self.messages = messages

    def get_topic_sender(self, *, topic_name):
        self.topics.append(topic_name)
        return _Context(_Sender(self.messages))


class _Response:
    status_code = 202

    def raise_for_status(self):
        return None


def test_incident_fans_out_with_managed_identity(monkeypatch):
    monkeypatch.setenv("SERVICE_BUS_NAMESPACE_FQDN", "example.servicebus.windows.net")
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")
    topics = []
    messages = []
    posts = []
    monkeypatch.setattr(operational_fanout, "DefaultAzureCredential", _Credential)
    monkeypatch.setattr(
        operational_fanout,
        "ServiceBusClient",
        lambda **_kwargs: _Context(_Client(topics, messages)),
    )
    monkeypatch.setattr(
        operational_fanout.requests,
        "post",
        lambda url, json, timeout: posts.append((url, json, timeout)) or _Response(),
    )

    operational_fanout.route_incident(
        event_type="tier_one.proposal.rejected",
        message="PAYLOAD_REQUIRED",
        correlation_id="corr-1",
        severity="MEDIUM",
        category="compliance",
    )

    assert topics == ["korenet-compliance-errors"]
    assert len(messages) == 1
    assert posts[0][0] == "https://example.invalid/teams"
    assert posts[0][2] == 10


def test_decision_publishes_to_quest_log(monkeypatch):
    monkeypatch.setenv("SERVICE_BUS_NAMESPACE_FQDN", "example.servicebus.windows.net")
    monkeypatch.setenv("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")
    topics = []
    monkeypatch.setattr(operational_fanout, "DefaultAzureCredential", _Credential)
    monkeypatch.setattr(
        operational_fanout,
        "ServiceBusClient",
        lambda **_kwargs: _Context(_Client(topics, [])),
    )

    operational_fanout.publish_decision(
        event_type="tier_one.proposal.created",
        correlation_id="corr-2",
        context={"executed": False},
    )

    assert topics == ["quest-decision-log"]
