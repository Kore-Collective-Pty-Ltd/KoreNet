FROM python:3.11-slim

# Build context: repo root (only the minimal korenet_infrastructure subset the
# rails router needs is copied — NOT the whole 9.7k-route monolith).
WORKDIR /app

RUN pip install --no-cache-dir fastapi uvicorn pydantic requests httpx paramiko defusedxml

COPY korenet_infrastructure/__init__.py korenet_infrastructure/__init__.py
COPY korenet_infrastructure/uetr.py korenet_infrastructure/uetr.py
COPY korenet_infrastructure/bic.py korenet_infrastructure/bic.py
COPY korenet_infrastructure/api/__init__.py korenet_infrastructure/api/__init__.py
COPY korenet_infrastructure/api/rails_router.py korenet_infrastructure/api/rails_router.py
COPY korenet_infrastructure/banking_rails korenet_infrastructure/banking_rails
COPY korenet_infrastructure/swift korenet_infrastructure/swift
COPY korenet_infrastructure/payment korenet_infrastructure/payment
COPY services/shared/payment_truth.py services/shared/payment_truth.py
COPY services/shared/payment_idempotency.py services/shared/payment_idempotency.py
COPY services/shared/koreid.py services/shared/koreid.py
COPY korenet_infrastructure/services/scaffold_persistence.py korenet_infrastructure/services/scaffold_persistence.py
COPY korenet_infrastructure/sovereign/ledger_sync.py korenet_infrastructure/sovereign/ledger_sync.py
COPY korenet_infrastructure/middleware/event_bus_singleton.py korenet_infrastructure/middleware/event_bus_singleton.py
COPY korenet_infrastructure/middleware/event_bus_connector.py korenet_infrastructure/middleware/event_bus_connector.py
COPY korenet_infrastructure/korenet_mtls_config.py korenet_infrastructure/korenet_mtls_config.py
COPY korenet_mtls_config.py korenet_mtls_config.py

# services/ and middleware/ __init__s eagerly import the whole platform —
# stub them; submodule imports still resolve.
RUN mkdir -p korenet_infrastructure/services korenet_infrastructure/sovereign korenet_infrastructure/middleware \
    && : > korenet_infrastructure/services/__init__.py \
    && : > korenet_infrastructure/middleware/__init__.py
COPY korenet_infrastructure/sovereign/__init__.py korenet_infrastructure/sovereign/__init__.py

COPY nostro-operations/nostro-services/rails-exec/app.py app.py

EXPOSE 8080
CMD ["python", "app.py"]
