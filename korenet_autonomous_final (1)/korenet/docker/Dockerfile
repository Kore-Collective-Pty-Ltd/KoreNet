FROM python:3.11.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
	PYTHONUNBUFFERED=1 \
	KORENET_SHADOW_MODE=true \
	KORENET_MONITOR_HOST=0.0.0.0 \
	KORENET_MONITOR_PORT=8090 \
	KORENET_MONITOR_DATA_DIR=/var/lib/korenet

WORKDIR /app
COPY ops/controller.py /app/controller.py

RUN groupadd --system --gid 10001 korenet \
	&& useradd --system --uid 10001 --gid korenet --home-dir /nonexistent --shell /usr/sbin/nologin korenet \
	&& mkdir -p /var/lib/korenet \
	&& chown -R 10001:10001 /var/lib/korenet

USER 10001:10001
EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
	CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8090/health', timeout=2).close()"]

ENTRYPOINT ["python", "/app/controller.py"]