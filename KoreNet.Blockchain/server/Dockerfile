FROM node:18-alpine
LABEL version="7.7.7"

# Set working directory
WORKDIR /app

# Create app user for security
RUN addgroup -g 1001 -S nodejs
RUN adduser -S korepay -u 1001

# Copy package files
COPY package*.json ./

<<<<<<< HEAD
# Install production dependencies from the committed lockfile. Lifecycle scripts,
# audit, and funding checks are disabled so ACR quick builds stay deterministic.
=======
# Install production dependencies from the committed lockfile so ACR quick builds
# do not spend time resolving the dependency graph at image-build time.
>>>>>>> origin/main
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund && npm cache clean --force

# Copy application code
COPY . .

# Create logs directory
RUN mkdir -p logs && chown -R korepay:nodejs logs

# Switch to non-root user
USER korepay

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD node healthcheck.js

# Expose port
EXPOSE 3000

# Start the application
CMD ["npm", "start"]