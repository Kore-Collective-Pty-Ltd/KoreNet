FROM nginx:1.27-alpine
COPY site/ /usr/share/nginx/html/
RUN printf 'server {\n\
  listen 80;\n\
  server_name _;\n\
  root /usr/share/nginx/html;\n\
  index index.html;\n\
  location /healthz { return 200 "ok"; add_header Content-Type text/plain; }\n\
  location / {\n\
    autoindex off;\n\
    add_header X-Content-Type-Options nosniff;\n\
    add_header Referrer-Policy no-referrer;\n\
    add_header Content-Disposition "inline";\n\
    types { application/pdf pdf; image/png png; image/jpeg jpg jpeg; text/html html; application/json json; }\n\
    default_type application/octet-stream;\n\
  }\n\
}\n' > /etc/nginx/conf.d/default.conf
EXPOSE 80
