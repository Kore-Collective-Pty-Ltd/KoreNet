#!/usr/bin/env python3
"""
Minimal static Swagger documentation server for KoreNet APIs
"""

from flask import Flask, jsonify, render_template_string
import json
import os

app = Flask(__name__)


def load_openapi_spec(filename):
    try:
        with open(f"/home/ubuntu/korenet-enhanced/deliverables/{filename}", "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading {filename}: {e}")
        return {}


SWAGGER_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet API Documentation</title>
    <link rel="stylesheet" type="text/css" href="https://unpkg.com/swagger-ui-dist@4.15.5/swagger-ui.css" />
    <style>
        html { box-sizing: border-box; overflow: -moz-scrollbars-vertical; overflow-y: scroll; }
        *, *:before, *:after { box-sizing: inherit; }
        body { margin:0; background: #fafafa; }
        .header { background: #1f2937; color: white; padding: 20px; text-align: center; }
        .header h1 { margin: 0; font-size: 2em; }
        .header p { margin: 10px 0 0 0; opacity: 0.8; }
    </style>
</head>
<body>
    <div class="header">
        <h1>KoreNet Enterprise API Documentation</h1>
        <p>Comprehensive Open Banking, Vault Management, and Multi-Signature Operations</p>
    </div>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@4.15.5/swagger-ui-bundle.js"></script>
    <script src="https://unpkg.com/swagger-ui-dist@4.15.5/swagger-ui-standalone-preset.js"></script>
    <script>
        window.onload = function() {
            const ui = SwaggerUIBundle({
                urls: [
                    {
                        url: '/api/korenet-api.json',
                        name: 'KoreNet Enterprise API v1'
                    },
                    {
                        url: '/api/openbanking-api.json', 
                        name: 'KoreNet Open Banking API v1'
                    }
                ],
                dom_id: '#swagger-ui',
                deepLinking: true,
                presets: [
                    SwaggerUIBundle.presets.apis,
                    SwaggerUIStandalonePreset
                ],
                plugins: [
                    SwaggerUIBundle.plugins.DownloadUrl
                ],
                layout: "StandaloneLayout",
                defaultModelsExpandDepth: 1,
                defaultModelExpandDepth: 1
            });
        };
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(SWAGGER_HTML)


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "KoreNet Static API Documentation",
            "apis": ["KoreNet Enterprise API v1", "KoreNet Open Banking API v1"],
        }
    )


@app.route("/api/korenet-api.json")
def korenet_api():
    spec = load_openapi_spec("KoreNet-API-v1-swagger.json")
    return jsonify(spec)


@app.route("/api/openbanking-api.json")
def openbanking_api():
    spec = load_openapi_spec("KoreNet-OpenBanking-API-v1-swagger.json")
    return jsonify(spec)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
