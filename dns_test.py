#!/usr/bin/env python3
import socket

services = [
    "korehq.korenet.cloud",
    "api.korenet.cloud",
    "vault.korenet.cloud",
    "command.korenet.cloud",
    "quest.korenet.cloud",
    "one.korenet.cloud",
    "watchdog.korenet.cloud",
    "sentinel.korenet.cloud",
    "doctor.korenet.cloud",
]

print("=== DNS Resolution Test ===")
for service in services:
    try:
        ip = socket.gethostbyname(service)
        print(f"{service} -> {ip}")
    except socket.gaierror as e:
        print(f"{service} -> DNS_FAILED: {e}")
