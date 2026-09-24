#!/usr/bin/env python3
"""
KoreDoctor Backlog Healer - Multi-cluster RabbitMQ/Redis backlog cleanup
"""
import yaml
import subprocess
import json
import datetime
from datetime import timezone
import os
import sys

CONFIG_FILE = os.environ.get("CONFIG_FILE", "/app/config.yaml")
LOG_DIR = os.environ.get("KOREDOCTOR_LOG_DIR", "/app/logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "backlog_healer.jsonl")


def now_iso():
    return datetime.datetime.now(timezone.utc).isoformat() + "Z"


def log(action, cluster, target, status, message=""):
    entry = {
        "time": now_iso(),
        "action": action,
        "cluster": cluster,
        "target": target,
        "status": status,
        "message": message,
    }
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")
    print(json.dumps(entry))


def run(cmd, check=False):
    print(f"[CMD] {cmd}")
    proc = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if proc.returncode != 0 and check:
        raise RuntimeError(f"cmd failed: {cmd}\nstderr:{proc.stderr}")
    return proc.stdout.strip()


def check_rabbitmq_backlog(namespace):
    """Check RabbitMQ queue depths"""
    rabbitmq_pods = run(
        f"kubectl get pods -n {namespace} -l app=rabbitmq -o jsonpath='{{.items[*].metadata.name}}'"
    )
    if not rabbitmq_pods:
        return []

    backlogs = []
    for pod in rabbitmq_pods.split():
        try:
            queues = run(
                f"kubectl exec -n {namespace} {pod} -- rabbitmqctl list_queues name messages"
            )
            for line in queues.split("\n")[1:]:
                if line.strip():
                    parts = line.split()
                    if len(parts) >= 2 and int(parts[1]) > 1000:
                        backlogs.append(
                            {"pod": pod, "queue": parts[0], "depth": int(parts[1])}
                        )
        except Exception as e:
            log("RabbitMQCheckError", namespace, pod, "ERROR", str(e))
    return backlogs


def check_redis_memory(namespace):
    """Check Redis memory usage"""
    redis_pods = run(
        f"kubectl get pods -n {namespace} -l app=redis -o jsonpath='{{.items[*].metadata.name}}'"
    )
    if not redis_pods:
        return []

    issues = []
    for pod in redis_pods.split():
        try:
            info = run(f"kubectl exec -n {namespace} {pod} -- redis-cli info memory")
            for line in info.split("\n"):
                if "used_memory_human" in line:
                    memory = line.split(":")[1].strip()
                    if "G" in memory and float(memory.replace("G", "")) > 5:
                        issues.append(
                            {"pod": pod, "memory": memory, "issue": "high_memory"}
                        )
        except Exception as e:
            log("RedisCheckError", namespace, pod, "ERROR", str(e))
    return issues


def heal_backlog(namespace, backlog_info):
    """Attempt to heal backlog issues"""
    for item in backlog_info:
        if item.get("queue"):
            pod = item["pod"]
            queue = item["queue"]
            try:
                run(
                    f"kubectl exec -n {namespace} {pod} -- rabbitmqctl purge_queue {queue}",
                    check=True,
                )
                log(
                    "BacklogPurged",
                    namespace,
                    f"{pod}/{queue}",
                    "SUCCESS",
                    f"Purged {item['depth']} messages",
                )
            except Exception as e:
                log("BacklogPurgeFailed", namespace, f"{pod}/{queue}", "ERROR", str(e))


def main():
    with open(CONFIG_FILE) as f:
        config = yaml.safe_load(f)

    log(
        "BacklogHealerStart", "global", "system", "INFO", "Starting backlog healer scan"
    )

    for cluster in config.get("clusters", []):
        cluster_name = cluster["name"]

        backlogs = check_rabbitmq_backlog(cluster_name)
        if backlogs:
            log(
                "BacklogDetected",
                cluster_name,
                "rabbitmq",
                "WARNING",
                f"Found {len(backlogs)} queues with backlog",
            )
            if config.get("auto_heal_backlog"):
                heal_backlog(cluster_name, backlogs)

        redis_issues = check_redis_memory(cluster_name)
        if redis_issues:
            log(
                "RedisMemoryHigh",
                cluster_name,
                "redis",
                "WARNING",
                f"Found {len(redis_issues)} Redis instances with high memory",
            )

    log(
        "BacklogHealerComplete",
        "global",
        "system",
        "SUCCESS",
        "Backlog healer scan completed",
    )


if __name__ == "__main__":
    main()
