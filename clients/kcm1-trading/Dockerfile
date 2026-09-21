# KoreTradeX operator workbench — static SPA served by nginx.
#
#   az acr build --registry korenetsacr --image kcm1-trading-frontend:TAG \
#     --file clients/kcm1-trading/Dockerfile clients/kcm1-trading
#
# Runs non-root (uid 10001, enforced by the k8s securityContext) with a
# read-only root filesystem. The nginx config is BAKED at build time (no
# runtime envsubst) so nothing has to be written into the read-only /etc/nginx,
# and nginx listens on 8080 (unprivileged) — never binding a privileged port.
FROM nginx:1.27-alpine

# Publish the operational workbench under the canonical asset names.
COPY workbench.html /usr/share/nginx/html/index.html
COPY workbench.js /usr/share/nginx/html/app.js
COPY workbench.css /usr/share/nginx/html/styles.css

# Final nginx config, baked directly over the stock main config. Remove the
# stock default server (it listens on privileged :80) and the template dir so
# the official entrypoint's ipv6/envsubst steps are no-ops under read-only rootfs.
COPY nginx.conf /etc/nginx/nginx.conf
RUN rm -f /etc/nginx/conf.d/default.conf \
    && rm -rf /etc/nginx/templates

EXPOSE 8080

# nginx master + workers run as the container uid; pid + all temp paths live
# under /tmp (writable emptyDir), so no write to the read-only rootfs is needed.
STOPSIGNAL SIGQUIT
CMD ["nginx", "-g", "daemon off;"]
