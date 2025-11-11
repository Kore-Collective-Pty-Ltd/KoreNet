FROM nginx:alpine

# Copy built files
COPY dist /usr/share/nginx/html

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Ensure config.json is present (should be in dist already)
RUN test -f /usr/share/nginx/html/config.json || echo '{"error": "config.json not found"}' > /usr/share/nginx/html/config.json

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
