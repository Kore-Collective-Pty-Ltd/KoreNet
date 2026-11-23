FROM python:3.12-slim

WORKDIR /app

# Non-root runtime.
RUN useradd --create-home --uid 10001 relayer

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY korebridge_relayer ./korebridge_relayer

USER relayer

# Fail-closed: DRY_RUN defaults to true inside the image; override via env when
# the corridor is provisioned and ready to submit real transactions.
ENV KOREBRIDGE_DRY_RUN=true

ENTRYPOINT ["python", "-m", "korebridge_relayer"]
