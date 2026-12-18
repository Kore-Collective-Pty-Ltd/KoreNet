FROM python:3.12-slim
LABEL version="7.7.7"

WORKDIR /app

COPY v13api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY v13api/app/ app/
COPY config/accounts/correspondent-index.json config/accounts/correspondent-index.json

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
