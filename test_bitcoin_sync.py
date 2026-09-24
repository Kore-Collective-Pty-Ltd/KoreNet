#!/usr/bin/env python3
import requests
import json
import base64
import time
import subprocess
import os


def test_bitcoin_rpc():
    url = "http://localhost:8332"

    try:
        result = subprocess.run(
            [
                "docker",
                "exec",
                "korenet-bitcoin-node",
                "cat",
                "/home/bitcoin/.bitcoin/.cookie",
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            cookie_auth = result.stdout.strip()
            user, password = cookie_auth.split(":")
            print(f"Using cookie authentication: {user}")
        else:
            user = os.getenv("BITCOIN_RPC_USER")
            password = os.getenv("BITCOIN_RPC_PASSWORD")
            if not user or not password:
                print(
                    "❌ BITCOIN_RPC_USER and BITCOIN_RPC_PASSWORD environment variables required"
                )
                return False
            print("Using environment credentials")
    except:
        user = os.getenv("BITCOIN_RPC_USER")
        password = os.getenv("BITCOIN_RPC_PASSWORD")
        if not user or not password:
            print(
                "❌ BITCOIN_RPC_USER and BITCOIN_RPC_PASSWORD environment variables required"
            )
            return False
        print("Using environment credentials")

    auth_string = base64.b64encode(f"{user}:{password}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_string}",
        "Content-Type": "application/json",
    }

    payload = {
        "jsonrpc": "1.0",
        "id": "test",
        "method": "getblockchaininfo",
        "params": [],
    }

    response = requests.post(url, json=payload, headers=headers)
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Bitcoin RPC Connected")
        print(f"Blocks: {result['result']['blocks']}")
        print(
            f"Sync Progress: {result['result'].get('verificationprogress', 0) * 100:.2f}%"
        )
        return True
    else:
        print(f"❌ RPC Connection Failed: {response.status_code}")
        return False


if __name__ == "__main__":
    test_bitcoin_rpc()
