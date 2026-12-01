FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY qsm_relay/ /app/qsm_relay/
ENV PYTHONPATH=/app
USER 10001
EXPOSE 8080
CMD ["uvicorn", "qsm_relay.app:app", "--host", "0.0.0.0", "--port", "8080"]
