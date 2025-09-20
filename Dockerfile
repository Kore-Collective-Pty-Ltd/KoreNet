FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . /app
VOLUME ["/data"]
ENTRYPOINT ["python", "scripts/generate_kip_reports.py"]
CMD ["--output-dir", "/data", "--formats", "pdf,xlsx,csv,json"]
