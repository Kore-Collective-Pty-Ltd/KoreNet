# KoreBTC federation watcher — peg-in/peg-out finality enforcer.
# Reads korebtc-fork-spec.v1.json (mounted via ConfigMap); fail-closed.
FROM python:3.12-slim

RUN useradd -r -u 1000 -m watcher
WORKDIR /app
COPY watcher.py /app/watcher.py

USER watcher
EXPOSE 8008
ENTRYPOINT ["python3", "/app/watcher.py"]
