#!/usr/bin/env python3
"""Mirror Azure Service Bus entity topology into the staging namespace.

Copies only entity metadata (queues, topics, subscriptions and non-default rules).
It never copies messages and never prints connection strings or keys. Authentication
material is resolved transiently through the already logged-in Azure CLI.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from azure.core.exceptions import ResourceExistsError
from azure.servicebus.management import ServiceBusAdministrationClient, TrueRuleFilter

DEFAULT_SOURCES = (
<<<<<<< origin/main
    ("korenetprod", "korenet-servicebus-premium"),
=======
    ("korenetprod", "korenet-servicebus"),
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    ("korenetprod", "korenet-bond-servicebus"),
)


@dataclass(frozen=True)
class SourceNamespace:
    resource_group: str
    namespace: str


def _az() -> str:
    return shutil.which("az") or shutil.which("az.cmd") or "az"


def _run_az(args: list[str]) -> str:
    proc = subprocess.run(
        [_az(), *args],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"az {' '.join(args)} failed")
    return proc.stdout.strip()


def _connection_string(resource_group: str, namespace: str) -> str:
    return _run_az(
        [
            "servicebus",
            "namespace",
            "authorization-rule",
            "keys",
            "list",
            "-g",
            resource_group,
            "--namespace-name",
            namespace,
            "-n",
            "RootManageSharedAccessKey",
            "--query",
            "primaryConnectionString",
            "-o",
            "tsv",
        ]
    )


def _admin(resource_group: str, namespace: str) -> ServiceBusAdministrationClient:
    return ServiceBusAdministrationClient.from_connection_string(
        _connection_string(resource_group, namespace)
    )


def _props(obj: Any, names: Iterable[str]) -> dict[str, Any]:
    return {
        name: getattr(obj, name)
        for name in names
        if getattr(obj, name, None) is not None
    }


TOPIC_PROPS = (
    "default_message_time_to_live",
    "max_size_in_megabytes",
    "requires_duplicate_detection",
    "duplicate_detection_history_time_window",
    "enable_batched_operations",
    "filtering_messages_before_publishing",
    "support_ordering",
    "auto_delete_on_idle",
    "enable_partitioning",
    "enable_express",
    "user_metadata",
    "max_message_size_in_kilobytes",
)

QUEUE_PROPS = (
    "auto_delete_on_idle",
    "dead_lettering_on_message_expiration",
    "default_message_time_to_live",
    "duplicate_detection_history_time_window",
    "enable_batched_operations",
    "enable_express",
    "enable_partitioning",
    "lock_duration",
    "max_delivery_count",
    "max_size_in_megabytes",
    "requires_duplicate_detection",
    "requires_session",
    "user_metadata",
    "max_message_size_in_kilobytes",
)

SUBSCRIPTION_PROPS = (
    "lock_duration",
    "requires_session",
    "default_message_time_to_live",
    "dead_lettering_on_message_expiration",
    "dead_lettering_on_filter_evaluation_exceptions",
    "max_delivery_count",
    "enable_batched_operations",
    "user_metadata",
    "auto_delete_on_idle",
)


def _call_with_retry(fn: Callable[[], Any], label: str, attempts: int = 4) -> Any:
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except ResourceExistsError:
            return None
        except Exception as exc:
            text = str(exc).lower()
            if "already" in text and ("exist" in text or "conflict" in text):
                return None
            if attempt == attempts:
                raise
            time.sleep(min(2**attempt, 10))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-resource-group", default="korenet-staging")
    parser.add_argument("--target-namespace", default="sb-korenet-staging")
    parser.add_argument(
        "--source",
        action="append",
        default=[],
        help="resource-group:namespace; repeatable. Defaults to the two production signal/bond namespaces.",
    )
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    sources = []
    for raw in args.source:
        rg, sep, namespace = raw.partition(":")
        if not sep or not rg or not namespace:
            raise SystemExit("--source must be resource-group:namespace")
        sources.append(SourceNamespace(rg, namespace))
    if not sources:
        sources = [SourceNamespace(*item) for item in DEFAULT_SOURCES]

    topics: dict[str, Any] = {}
    queues: dict[str, Any] = {}
    subscriptions: dict[tuple[str, str], Any] = {}
    rules: dict[tuple[str, str, str], Any] = {}

    for source in sources:
        print(f"reading topology metadata: {source.resource_group}/{source.namespace}")
        admin = _admin(source.resource_group, source.namespace)
        for topic in admin.list_topics():
            topics.setdefault(topic.name, topic)
            for subscription in admin.list_subscriptions(topic.name):
                key = (topic.name, subscription.name)
                subscriptions.setdefault(key, subscription)
                for rule in admin.list_rules(topic.name, subscription.name):
                    rules.setdefault((topic.name, subscription.name, rule.name), rule)
        for queue in admin.list_queues():
            queues.setdefault(queue.name, queue)

    both = sorted(set(topics) & set(queues))
    if both:
        raise SystemExit(
            "cannot mirror namespace union: names exist as both topic and queue: "
            + ",".join(both[:20])
        )

    target = _admin(args.target_resource_group, args.target_namespace)
    existing_topics = {item.name for item in target.list_topics()}
    existing_queues = {item.name for item in target.list_queues()}

    topic_ops = [
        (name, value)
        for name, value in sorted(topics.items())
        if name not in existing_topics
    ]
    queue_ops = [
        (name, value)
        for name, value in sorted(queues.items())
        if name not in existing_queues
    ]

    print(
        "topology union: "
        f"topics={len(topics)} queues={len(queues)} subscriptions={len(subscriptions)} rules={len(rules)}; "
        f"target missing topics={len(topic_ops)} queues={len(queue_ops)}"
    )
    if args.dry_run:
        return 0

    workers = max(1, args.workers)

    def create_topic(item: tuple[str, Any]) -> str:
        name, topic = item
        kwargs = _props(topic, TOPIC_PROPS)
        # Production retains a small number of legacy 80 GiB topic definitions.
        # A new Standard namespace accepts only 1-5 GiB; cap those legacy values
        # while preserving every other topic property.
        if int(kwargs.get("max_size_in_megabytes") or 0) > 5120:
            kwargs["max_size_in_megabytes"] = 5120
        _call_with_retry(
            lambda: target.create_topic(name, **kwargs),
            f"topic/{name}",
        )
        return name

    def create_queue(item: tuple[str, Any]) -> str:
        name, queue = item
        kwargs = _props(queue, QUEUE_PROPS)
        if int(kwargs.get("max_size_in_megabytes") or 0) > 5120:
            kwargs["max_size_in_megabytes"] = 5120
        _call_with_retry(
            lambda: target.create_queue(name, **kwargs),
            f"queue/{name}",
        )
        return name

    failures: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for label, future in zip(
            [f"topic/{x[0]}" for x in topic_ops],
            concurrent.futures.as_completed([pool.submit(create_topic, item) for item in topic_ops]),
        ):
            try:
                future.result()
            except Exception as exc:
                failures.append(f"{label}: {exc}")
        for label, future in zip(
            [f"queue/{x[0]}" for x in queue_ops],
            concurrent.futures.as_completed([pool.submit(create_queue, item) for item in queue_ops]),
        ):
            try:
                future.result()
            except Exception as exc:
                failures.append(f"{label}: {exc}")

        # Refresh after entity creation. Subscription creation is idempotent and the
        # default True rule is implicit, so only non-default/non-True rules need work.
        existing_subs: set[tuple[str, str]] = set()
        for topic_name in topics:
            try:
                existing_subs.update(
                    (topic_name, item.name) for item in target.list_subscriptions(topic_name)
                )
            except Exception:
                pass

        sub_ops = [
            (key, value) for key, value in sorted(subscriptions.items()) if key not in existing_subs
        ]

        def create_subscription(item: tuple[tuple[str, str], Any]) -> tuple[str, str]:
            (topic_name, sub_name), subscription = item
            _call_with_retry(
                lambda: target.create_subscription(
                    topic_name,
                    sub_name,
                    **_props(subscription, SUBSCRIPTION_PROPS),
                ),
                f"subscription/{topic_name}/{sub_name}",
            )
            return topic_name, sub_name

        sub_futures = [pool.submit(create_subscription, item) for item in sub_ops]
        for future in concurrent.futures.as_completed(sub_futures):
            try:
                future.result()
            except Exception as exc:
                failures.append(f"subscription: {exc}")

        def copy_rule(item: tuple[tuple[str, str, str], Any]) -> None:
            (topic_name, sub_name, rule_name), rule = item
            if rule_name == "$Default" and isinstance(rule.filter, TrueRuleFilter):
                return
            if rule_name == "$Default":
                _call_with_retry(
                    lambda: target.update_rule(topic_name, sub_name, rule),
                    f"rule/{topic_name}/{sub_name}/{rule_name}",
                )
            else:
                _call_with_retry(
                    lambda: target.create_rule(
                        topic_name,
                        sub_name,
                        rule_name,
                        filter=rule.filter,
                        action=rule.action,
                    ),
                    f"rule/{topic_name}/{sub_name}/{rule_name}",
                )

        rule_futures = [pool.submit(copy_rule, item) for item in sorted(rules.items())]
        for future in concurrent.futures.as_completed(rule_futures):
            try:
                future.result()
            except Exception as exc:
                failures.append(f"rule: {exc}")

    final_topics = sum(1 for _ in target.list_topics())
    final_queues = sum(1 for _ in target.list_queues())
    print(f"target now: topics={final_topics} queues={final_queues}")
    if failures:
        print(f"completed with {len(failures)} failures", file=sys.stderr)
        for failure in failures[:20]:
            print(failure, file=sys.stderr)
        return 1
    print("service bus topology mirror complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
