FROM node:16-alpine
LABEL version="77.7.7"

WORKDIR /app

COPY deploy-treasury-dashboard.sh /app/

RUN apk add --no-cache bash && \
    chmod +x /app/deploy-treasury-dashboard.sh

EXPOSE 3001

CMD ["/bin/bash", "-c", "/app/deploy-treasury-dashboard.sh"]
