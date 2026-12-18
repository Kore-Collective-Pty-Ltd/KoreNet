FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY services/usettl-control-plane/ /app/services/usettl-control-plane/
COPY config/onboarding/usettl-five-institution-prepared-pairings.v1.json /app/config/onboarding/
COPY config/onboarding/usettl-control-plane-bank-terms.v1.json /app/config/onboarding/
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin usettl && chown -R 10001:10001 /app
USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/services/usettl-control-plane/server.py", "--host", "0.0.0.0", "--port", "8080"]
