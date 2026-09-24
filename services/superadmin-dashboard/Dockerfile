FROM python:3.11-slim

WORKDIR /app

COPY superadmin-dashboard/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY superadmin-dashboard/ .
COPY shared/ /shared/

RUN find /app /shared -type f -name '*.pyc' -delete \
	&& find /app /shared -type d -name '__pycache__' -empty -delete \
	&& useradd -m -u 1000 appuser
USER appuser

EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "4", "--timeout", "120", "truthful_app:app"]
