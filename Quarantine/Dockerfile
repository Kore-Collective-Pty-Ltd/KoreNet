# GENERATED Dockerfile — produced by remediate_estate_gaps.py
# Review entrypoint and ports before any deployment.
FROM node:20-slim
WORKDIR /app
COPY . .
RUN if [ -f package.json ]; then npm ci --omit=dev || npm install --omit=dev; fi
CMD ["node", "index.js"]
