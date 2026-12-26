FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN pip install --no-cache-dir \
    "fastapi>=0.110,<1.0" \
    "uvicorn[standard]>=0.29,<1.0" \
    "pydantic>=2.6,<3.0" \
    "PyJWT[crypto]>=2.8,<3.0" \
    "azure-identity>=1.16,<2.0" \
    "azure-servicebus>=7.12,<8.0"

COPY main.py engine.py security.py registry-spec.json ./

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
