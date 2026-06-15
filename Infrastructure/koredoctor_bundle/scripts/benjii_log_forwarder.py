#!/usr/bin/env python3
"""
Benjii Command Center Log Forwarder - Sends KoreDoctor JSONL logs to BPU
"""
import os
import time
import json
import requests
from pathlib import Path

BPU_ENDPOINT = os.environ.get(
    "BPU_ENDPOINT", "http://bpu-livinci.korenet-prod.svc.cluster.local:8080"
)
LOG_DIR = os.environ.get("KOREDOCTOR_LOG_DIR", "/var/log/koredoctor")
WEBHOOK_URL = f"{BPU_ENDPOINT}/koredoctor/logs"


def forward_logs():
    """Forward JSONL logs to Benjii Command Center"""
    log_file = Path(LOG_DIR) / "remediation_log.jsonl"
    if not log_file.exists():
        print(f"Log file not found: {log_file}")
        return

    last_position = 0
    position_file = Path(LOG_DIR) / ".log_position"

    if position_file.exists():
        last_position = int(position_file.read_text().strip())

    with open(log_file) as f:
        f.seek(last_position)
        new_logs = []

        for line in f:
            if line.strip():
                try:
                    entry = json.loads(line)
                    new_logs.append(entry)
                except json.JSONDecodeError:
                    pass

        new_position = f.tell()

    if new_logs:
        try:
            response = requests.post(
                WEBHOOK_URL, json={"logs": new_logs, "source": "koredoctor"}, timeout=10
            )
            if response.status_code == 200:
                position_file.write_text(str(new_position))
                print(
                    f"✅ Forwarded {len(new_logs)} log entries to Benjii Command Center"
                )
            else:
                print(f"⚠️  Failed to forward logs: HTTP {response.status_code}")
        except Exception as e:
            print(f"❌ Error forwarding logs: {e}")


if __name__ == "__main__":
    while True:
        forward_logs()
        time.sleep(60)
