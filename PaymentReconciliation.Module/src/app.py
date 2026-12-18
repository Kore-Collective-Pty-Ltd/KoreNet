"""
Universal Payment Reconciliation API
Flask microservice for processing settlements from all 14 banks
Uses PACS webhook endpoint pattern for universal compatibility
"""

import logging
import os

from flask import Flask, jsonify
from flask_cors import CORS
from models import init_db
from routes import admin_bp, webhook_bp

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

app.register_blueprint(webhook_bp)
app.register_blueprint(admin_bp)


@app.route("/", methods=["GET"])
def root():
    """Root endpoint"""
    return (
        jsonify(
            {
                "service": "KoreNet Universal Payment Reconciliation",
                "version": "1.0.0",
                "endpoints": {
                    "webhook": "/webhook/pacs",
                    "admin_reconcile": "/admin/reconcile",
                    "admin_unmatched": "/admin/unmatched",
                    "admin_stats": "/admin/stats",
                    "admin_logs": "/admin/logs",
                },
            }
        ),
        200,
    )


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "service": "payment-reconciliation"}), 200


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(e):
    logger.exception("Internal server error")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    logger.info("Initializing database...")
    init_db()

    port = int(os.getenv("PORT", 5000))
    logger.info(f"Starting Universal Payment Reconciliation API on port {port}")

    app.run(
        host="0.0.0.0", port=port, debug=os.getenv("DEBUG", "False").lower() == "true"
    )
