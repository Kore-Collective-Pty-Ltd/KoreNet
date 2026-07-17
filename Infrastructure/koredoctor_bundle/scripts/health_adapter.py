#!/usr/bin/env python3
"""
Kore Health Adapter - Converts gRPC health checks to HTTP for Kubernetes probes
"""
from flask import Flask, jsonify
import subprocess
import os

app = Flask(__name__)

GRPC_HOST = os.environ.get("GRPC_HOST", "localhost")
GRPC_PORT = os.environ.get("GRPC_PORT", "5001")


@app.route("/health")
def health():
    """HTTP health endpoint that checks gRPC health"""
    try:
        result = subprocess.run(
            ["/usr/local/bin/grpc_health_probe", "-addr", f"{GRPC_HOST}:{GRPC_PORT}"],
            capture_output=True,
            timeout=5,
        )

        if result.returncode == 0:
            return jsonify({"status": "healthy", "grpc_status": "serving"}), 200
        else:
            return (
                jsonify(
                    {
                        "status": "unhealthy",
                        "grpc_status": "not_serving",
                        "error": result.stderr.decode(),
                    }
                ),
                503,
            )
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 503


@app.route("/liveness")
def liveness():
    """Simple liveness probe"""
    return jsonify({"status": "alive"}), 200


@app.route("/readiness")
def readiness():
    """Readiness probe that checks gRPC"""
    return health()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
