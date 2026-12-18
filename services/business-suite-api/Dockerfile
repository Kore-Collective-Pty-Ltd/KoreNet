# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Non-root runtime user (KoreNet doctrine).
RUN groupadd --system app && useradd --system --gid app --no-create-home app

COPY services/business-suite-api/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Minimal slice of the korenet_infrastructure package needed by the business
# suite routers (business_suite/*, business_module_base, project_office_router,
# persistence). The heavy core app module is intentionally NOT copied.
COPY korenet_infrastructure ./korenet_infrastructure
COPY services/business-suite-api/app.py ./

USER app

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz').status==200 else 1)"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
