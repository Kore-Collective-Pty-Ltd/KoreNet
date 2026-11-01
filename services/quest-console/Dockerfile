FROM python:3.11-slim

WORKDIR /app

COPY services/quest-console/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY services/shared/benjii_eventbus.py services/shared/benjii_runtime_domain.py /app/shared/
COPY config/quest/ /app/config/quest/
COPY services/quest-console/ /app/quest-console/

ENV QUEST_SPEC_PATH=/app/config/quest/quest-hyperledger-quantum.v3.yaml \
    QUEST_EVIDENCE_PATH=/app/config/quest/evidence-register.yaml
WORKDIR /app/quest-console

RUN useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--timeout", "60", "app:app"]
