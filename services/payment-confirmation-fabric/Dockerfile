FROM python:3.12-slim-bookworm
ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb
RUN dpkg -i /tmp/packages-microsoft-prod.deb \
	&& apt-get update \
	&& ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 libcurl4 unixodbc \
	&& rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb
# Build context is the repository root (estate CI: docker build -f <Dockerfile> .).
WORKDIR /app
ARG SOURCE_SHA
LABEL org.opencontainers.image.revision=${SOURCE_SHA}
COPY services/payment-confirmation-fabric/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/payment-confirmation-fabric/pcf ./pcf
# fencing.py is canonical in services/shared (leader election for the watch loop).
COPY services/shared/fencing.py ./fencing.py
# Canonical payment-truth contract (single source of truth in services/shared).
COPY services/shared/koreid.py services/shared/payment_truth.py ./
COPY config/omegafinal/data-authority.v1.yaml ./config/omegafinal/data-authority.v1.yaml
COPY config/omegafinal/no-recredit-register.v1.yaml ./config/omegafinal/no-recredit-register.v1.yaml
RUN groupadd --gid 1000 korenet \
	&& useradd --uid 1000 --gid korenet --home-dir /app --shell /usr/sbin/nologin korenet
USER 1000:1000
EXPOSE 8080
CMD ["uvicorn", "pcf.app:app", "--host", "0.0.0.0", "--port", "8080"]
