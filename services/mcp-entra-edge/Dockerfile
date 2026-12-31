FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py chatgpt_policy.py delegated_workiq.py chatgpt-tool-policy.v1.yaml ./
# Staged by: python services/mcp-entra-edge/stage_plugin.py (run from repo root)
COPY plugin ./plugin
# Fail the build if the runtime files cannot start without the source checkout.
RUN ENTRA_TENANT_ID=fixture ENTRA_CLIENT_ID=fixture MCP_UPSTREAM_TOKEN=fixture \
    python -c "import sys, app; sys.exit(app.POLICY is None)"
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
