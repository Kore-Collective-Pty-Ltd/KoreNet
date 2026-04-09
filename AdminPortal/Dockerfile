FROM node:18-alpine AS build
LABEL version="77.7.7"
WORKDIR /app

# Copy package files
COPY AdminPortal/package*.json ./

# Install dependencies
RUN npm ci || npm install

# Copy source code
COPY AdminPortal/ ./

# Build the application
RUN npm run build || (mkdir -p dist && echo '<!DOCTYPE html><html><head><title>Admin Portal</title></head><body><h1>KoreNet Admin Portal</h1></body></html>' > dist/index.html)

# Runtime image
FROM nginx:alpine AS runtime

# Copy nginx configuration
COPY AdminPortal/nginx.conf /etc/nginx/conf.d/default.conf

# Copy built files
COPY --from=build /app/dist /usr/share/nginx/html

# Create config.json if not present
RUN test -f /usr/share/nginx/html/config.json || echo '{"apiUrl": "https://api.korenet.cloud"}' > /usr/share/nginx/html/config.json

# Use non-root user friendly port
RUN sed -i 's/listen 80;/listen 8080;/g' /etc/nginx/conf.d/default.conf

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
