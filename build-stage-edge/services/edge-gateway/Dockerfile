FROM python:3.12-slim

WORKDIR /app

COPY services/edge-gateway/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# banking_rails provides the shared SFTP collector primitives (pinned host key,
# no anonymous auth, partial-read refusal). stdlib-only at module level.
COPY korenet_infrastructure/ /app/korenet_infrastructure/
COPY services/edge-gateway/ /app/

ENV PYTHONPATH=/app
USER 10001

EXPOSE 8080
CMD ["uvicorn", "edge_gateway.app:app", "--host", "0.0.0.0", "--port", "8080"]
