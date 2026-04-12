FROM node:20-alpine
LABEL version="7.7.7"

WORKDIR /app

RUN npm init -y && npm install express stripe

COPY server.js /app/server.js

EXPOSE 3000

ENV NODE_ENV=production
ENV PORT=3000

CMD ["node", "server.js"]
