FROM nginxinc/nginx-unprivileged:1.27-alpine
LABEL app.kubernetes.io/name="bank-acceptance-factory" app.kubernetes.io/part-of="korenet"

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY site/ /usr/share/nginx/html/

EXPOSE 8080
USER nginx
