FROM node:18-alpine
LABEL version="77.7.7"

WORKDIR /app

# Copy package files from symbolic-login directory
COPY symbolic-login/package*.json ./

# Install dependencies
RUN npm ci --only=production

# Copy application source from symbolic-login directory
COPY symbolic-login/server.js ./
COPY symbolic-login/database/ ./database/
COPY symbolic-login/.env ./

# Create non-root user for security
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nodejs -u 1001

# Change ownership of the app directory to nodejs user
RUN chown -R nodejs:nodejs /app
USER nodejs

# Expose port for authentication service
EXPOSE 3001

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD node -e "const http = require('http'); const req = http.request({hostname: 'localhost', port: 3001, path: '/health', method: 'GET'}, (res) => { process.exit(res.statusCode === 200 ? 0 : 1); }); req.on('error', () => process.exit(1)); req.end();"

# Default command runs the authentication server
CMD ["node", "server.js"]