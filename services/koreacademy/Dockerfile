FROM python:3.11-slim

LABEL org.opencontainers.image.title="KoreAcademy" \
      org.opencontainers.image.vendor="KoreNet" \
      org.opencontainers.image.licenses="Proprietary"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

# Non-root runtime user with a writable HOME. gunicorn's control socket lives
# under $HOME/.gunicorn; with readOnlyRootFilesystem the deployment mounts a
# writable emptyDir over /home/appuser so the socket can be created (otherwise
# the worker returns empty replies and nginx serves 503).
RUN useradd -m -u 1000 appuser
USER appuser

ENV HOME=/home/appuser \
    KORENET_API_BASE=http://korenet-api:8000

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--threads", "8", "--timeout", "120", "app:app"]
