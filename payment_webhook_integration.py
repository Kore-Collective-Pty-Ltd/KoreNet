#!/usr/bin/env python3
"""
KoreNet Payment Webhook Integration
Flask webhook endpoint for automatic PDF generation on every payment
"""

from flask import Flask, request, jsonify
import json
import os
import datetime
from automated_payment_pdf_service import AutomatedPaymentPDFService
import logging

app = Flask(__name__)

pdf_service = AutomatedPaymentPDFService()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@app.route("/webhook/payment-processed", methods=["POST"])
def payment_processed_webhook():
    """Webhook endpoint triggered when a payment is processed"""

    try:
        payment_data = request.get_json()

        if not payment_data:
            return jsonify({"error": "No payment data provided"}), 400

        logger.info(
            f"Received payment webhook: {payment_data.get('transferId', 'Unknown')}"
        )

        result = pdf_service.process_payment_webhook(payment_data)

        if result.get("status") == "success":
            return (
                jsonify(
                    {
                        "status": "success",
                        "message": "PDF generated and delivered automatically",
                        "pdf_filename": result.get("pdf_generated"),
                        "kore_id": result.get("kore_id"),
                        "payment_type": result.get("payment_type"),
                    }
                ),
                200,
            )
        else:
            return (
                jsonify(
                    {
                        "status": "error",
                        "message": "Failed to generate PDF",
                        "error": result.get("error"),
                    }
                ),
                500,
            )

    except Exception as e:
        logger.error(f"Webhook processing error: {str(e)}")
        return (
            jsonify(
                {"status": "error", "message": "Internal server error", "error": str(e)}
            ),
            500,
        )


@app.route("/webhook/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    return (
        jsonify(
            {
                "status": "healthy",
                "service": "KoreNet Automated Payment PDF Service",
                "version": "2.0.0",
            }
        ),
        200,
    )


@app.route("/webhook/test-pdf", methods=["POST"])
def test_pdf_generation():
    """Test endpoint for PDF generation"""

    test_payment = {
        "transferId": "TEST-" + str(int(datetime.datetime.now().timestamp())),
        "amount": 50000.00,
        "currency": "ZAR",
        "beneficiaryName": "Test Beneficiary",
        "accountNumber": "1234567890",
        "bankName": "Test Bank",
        "swiftCode": "TESTZAJJ",
        "branchCode": "123456",
        "purpose": "Test Payment for PDF Generation",
        "beneficiaryCountry": "SOUTH AFRICA",
    }

    result = pdf_service.process_payment_webhook(test_payment)
    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
