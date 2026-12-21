#!/usr/bin/env python3
import requests
import json
import base64
import time
import os
from datetime import datetime


def monitor_sync_progress():
    url = "http://localhost:8332"
    user = os.getenv("BITCOIN_RPC_USER")
    password = os.getenv("BITCOIN_RPC_PASSWORD")

    if not user or not password:
        print(
            "❌ BITCOIN_RPC_USER and BITCOIN_RPC_PASSWORD environment variables required"
        )
        return

    auth_string = base64.b64encode(f"{user}:{password}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_string}",
        "Content-Type": "application/json",
    }

    while True:
        try:
            payload = {
                "jsonrpc": "1.0",
                "id": "monitor",
                "method": "getblockchaininfo",
                "params": [],
            }

            response = requests.post(url, json=payload, headers=headers)
            if response.status_code == 200:
                result = response.json()["result"]
                blocks = result["blocks"]
                progress = result.get("verificationprogress", 0) * 100

                print(f"[{datetime.now()}] Blocks: {blocks}, Sync: {progress:.2f}%")

                if progress >= 99.9:
                    print("✅ Bitcoin node fully synchronized!")
                    break
            else:
                print(f"❌ RPC Error: {response.status_code}")

            time.sleep(30)

        except Exception as e:
            print(f"❌ Monitor Error: {e}")
            time.sleep(30)


if __name__ == "__main__":
    monitor_sync_progress()
