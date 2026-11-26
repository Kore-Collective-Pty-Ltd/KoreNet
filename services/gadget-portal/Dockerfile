# gadget.korenet.cloud — Mission Control SPA build.
# Stage 1: build the static bundle. Stage 2: serve via nginx and proxy
# /api + /health to the in-cluster KoreNet Prime Agent OS (ClusterIP: korenet-prime).
FROM node:22-alpine AS build
WORKDIR /app
COPY gadget-portal/package.json gadget-portal/package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY gadget-portal/ ./
COPY shared/omegafinal_product_fabric.v1.json ../shared/omegafinal_product_fabric.v1.json
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine
# Unprivileged nginx: runs as uid 101, listens on 8080, writable temp dirs — no
# root needed (matches the k8s runAsNonRoot:101 securityContext).
COPY gadget-portal/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
