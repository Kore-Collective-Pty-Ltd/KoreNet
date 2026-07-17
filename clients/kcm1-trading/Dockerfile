# KCM1 Trading front-end — static SPA served by nginx (read-only console).
FROM nginx:1.27-alpine

# Non-root, read-only-rootfs friendly: nginx writes only under /tmp and /var/cache.
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app \
    && sed -i 's/user  nginx;//' /etc/nginx/nginx.conf 2>/dev/null || true

# App assets
COPY index.html app.js styles.css /usr/share/nginx/html/
# nginx config is templated at runtime (KORETRADEX_UPSTREAM) via envsubst.
COPY nginx.conf /etc/nginx/templates/nginx.conf.template

ENV KORETRADEX_UPSTREAM=koretradex-platform.default.svc.cluster.local:80

# The official nginx entrypoint runs envsubst over /etc/nginx/templates/*.template
# into /etc/nginx/nginx.conf-style output; we substitute only our own var.
ENV NGINX_ENVSUBST_OUTPUT_DIR=/etc/nginx
ENV NGINX_ENVSUBST_TEMPLATE_SUFFIX=.template

EXPOSE 8080
USER 10001

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1
