# FNB QA harness — QA-only egress to https://api.p.fnb.co.za/apigateway.
# Context is this directory, not services/ — the parent holds ~47k files and
# stalls the ACR client while packing.
#   az acr build --registry korenetsacr --image fnb-qa-harness:TAG \
#     --file Dockerfile services/fnb-qa-harness
#
# The QA date plan is NOT baked in. It arrives as a ConfigMap at
# FNB_QA_CALENDAR_PATH so a new plan from FNB is a config roll, not a rebuild.
# Without it the harness stays READY and still authenticates; only routes that
# default a QA date refuse, and /readyz names the gap under "advisories".
FROM python:3.11-slim
WORKDIR /app
# Plain-ASCII pip output; unicode spinners crash the Windows az acr build client.
ENV PIP_PROGRESS_BAR=off PIP_NO_COLOR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ENV FNB_QA_CALENDAR_PATH=/etc/fnb/qa-calendar.json
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG CACHEBUST=0
COPY config.py qa_calendar.py fnb_qa_client.py eventbus.py app.py smoke.py /app/
RUN useradd -m -u 1000 appuser
USER appuser
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "2"]
