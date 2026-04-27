FROM nginx:alpine
RUN mkdir -p /usr/share/nginx/html/dist && \
    echo '<!DOCTYPE html><html><head><meta charset="UTF-8"><title>KoreNet Control Center</title></head><body><div id="root"></div><script>window.__KORENET_APP__="controlcenter";</script></body></html>' \
    > /usr/share/nginx/html/dist/index.html
RUN echo 'server { listen 8080; server_name _; root /usr/share/nginx/html/dist; index index.html; location / { try_files $uri $uri/ /index.html; } location /health { access_log off; return 200 "healthy\n"; add_header Content-Type text/plain; } }' > /etc/nginx/conf.d/default.conf
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
