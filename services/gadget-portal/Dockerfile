# gadget.korenet.cloud — Mission Control SPA build.
# Stage 1: build the static bundle. Stage 2: serve via nginx and proxy
# /api + /health to the in-cluster KoreNet Prime Agent OS (ClusterIP: korenet-prime).
FROM node:22-alpine AS build
WORKDIR /app
COPY gadget-portal/package.json gadget-portal/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY gadget-portal/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY gadget-portal/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
