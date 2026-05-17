FROM nginx:alpine
RUN mkdir -p /usr/share/nginx/html/dist && \
    echo '<!DOCTYPE html><html><head><meta charset="UTF-8"><title>KoreNet Control Center</title></head><body><div id="root"></div><script>window.__KORENET_APP__="controlcenter";</script></body></html>' \
    > /usr/share/nginx/html/dist/index.html
EXPOSE 8080
