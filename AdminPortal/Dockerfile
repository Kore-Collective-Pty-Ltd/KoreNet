FROM node:18-alpine AS build
LABEL version="7.7.7"
WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci || npm install

# Copy source code
COPY . ./

# Build the application
RUN npm run build

# Runtime image
FROM nginx:alpine AS runtime

# Use a custom main nginx config that keeps runtime files under /tmp and
# remains compatible with the cluster's ConfigMap-managed server block.
COPY nginx-main.conf /etc/nginx/nginx.conf

# Copy nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy built files into nginx's document root
COPY --from=build /app/dist/ /usr/share/nginx/html/

# Create config.json if not present
RUN test -f /usr/share/nginx/html/config.json || echo '{"apiUrl": "https://api.korenet.cloud"}' > /usr/share/nginx/html/config.json

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
