FROM node:20-alpine

WORKDIR /app

COPY Verify.Service/package.json ./
RUN npm install --production

COPY Verify.Service/server.js ./
COPY Verify.Service/public/ ./public/

EXPOSE 8080

ENV PORT=8080
ENV NODE_ENV=production

CMD ["node", "server.js"]
