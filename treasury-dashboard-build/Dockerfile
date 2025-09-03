FROM node:16-alpine

WORKDIR /app

COPY deploy-treasury-dashboard.sh /app/

RUN apk add --no-cache bash && \
    chmod +x /app/deploy-treasury-dashboard.sh

EXPOSE 3001

CMD ["/bin/bash", "-c", "/app/deploy-treasury-dashboard.sh"]
