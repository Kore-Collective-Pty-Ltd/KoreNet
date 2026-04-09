# Multi-stage build for React/Vite application
FROM node:20-alpine AS builder
LABEL version="77.7.7"

WORKDIR /app

# Copy package files from GlobalMesh.Dashboard subdirectory
COPY GlobalMesh.Dashboard/package.json ./
COPY GlobalMesh.Dashboard/package-lock.json* ./

# Install dependencies
RUN npm install

# Copy source code from GlobalMesh.Dashboard
COPY GlobalMesh.Dashboard/ .

# Build the application
RUN npm run build

# Production stage
FROM nginx:alpine

# Copy built assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy custom nginx config if needed
COPY <<EOF /etc/nginx/conf.d/default.conf
server {
    listen 80;
    server_name localhost;
    
    location / {
        root /usr/share/nginx/html;
        index index.html index.htm;
        try_files \$uri \$uri/ /index.html;
    }
    
    # Health check endpoint
    location /health {
        access_log off;
        return 200 "healthy\n";
        add_header Content-Type text/plain;
    }
}
EOF

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
