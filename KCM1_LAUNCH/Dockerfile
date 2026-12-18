FROM node:18-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY app/ ./app/

EXPOSE 3000

USER node

CMD ["node", "app/server.js"]
