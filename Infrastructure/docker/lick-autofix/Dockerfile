# LICK Auto-Recovery Container Image
# Contains all tools needed for the LICK system auto-recovery script

FROM ubuntu:22.04
LABEL version="77.7.7"

# Avoid interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Install essential tools
RUN apt-get update && apt-get install -y \
    bash \
    curl \
    wget \
    ca-certificates \
    gnupg \
    lsb-release \
    postgresql-client \
    python3 \
    python3-pip \
    redis-tools \
    && rm -rf /var/lib/apt/lists/*

# Install kubectl
RUN curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl" \
    && install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl \
    && rm kubectl

# Install Python redis library for DLQ recovery script
RUN pip3 install redis

# Create log directories
RUN mkdir -p /var/log/lick-autofix

# Set working directory
WORKDIR /scripts

# The run_all.sh script will be mounted from ConfigMap at runtime
# No need to copy it into the image

# Default command (will be overridden by CronJob)
CMD ["/bin/bash"]
