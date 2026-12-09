FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py chatgpt_policy.py delegated_workiq.py chatgpt-tool-policy.v1.yaml ./
# Staged by: python services/mcp-entra-edge/stage_plugin.py (run from repo root)
COPY plugin ./plugin
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
