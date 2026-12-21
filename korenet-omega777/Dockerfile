FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir .

COPY . /app/omega777/

ENV PYTHONPATH=/app

EXPOSE 8777

CMD ["uvicorn", "omega777.api_gateway:app", "--host", "0.0.0.0", "--port", "8777", "--log-level", "info"]
