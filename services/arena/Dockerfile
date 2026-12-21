FROM python:3.12-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
	&& apt-get update \
	&& ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libcurl4 unixodbc \
	&& rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb
# Build context is the repository root (estate CI: docker build -f <Dockerfile> .).
WORKDIR /app
COPY services/arena/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/shared/agent_self_heartbeat.py /app/
COPY services/arena/arena ./arena
EXPOSE 8080
CMD ["uvicorn", "arena.app:app", "--host", "0.0.0.0", "--port", "8080"]
