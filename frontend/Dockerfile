# Multi-stage build for KoreNet VIP Portal Frontend
FROM node:18-alpine AS builder
LABEL version="7.7.7"

ARG PORTAL_VARIANT=default
ENV REACT_APP_PORTAL_VARIANT=${PORTAL_VARIANT}

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy source code
COPY . .

# Build the application
RUN npm run build

# Production stage
FROM nginx:alpine

ARG PORTAL_VARIANT=default

# Select the KCM-specific proxy and fail-closed API posture only for KCM builds.
COPY nginx.conf /tmp/nginx.default.conf
COPY nginx.kcm1.conf /tmp/nginx.kcm1.conf
RUN if [ "$PORTAL_VARIANT" = "kcm1" ]; then \
      cp /tmp/nginx.kcm1.conf /etc/nginx/conf.d/default.conf; \
    else \
      cp /tmp/nginx.default.conf /etc/nginx/conf.d/default.conf; \
    fi && rm -f /tmp/nginx.default.conf /tmp/nginx.kcm1.conf

# Copy built assets from builder stage
COPY --from=builder /app/build /usr/share/nginx/html

RUN if [ "$PORTAL_VARIANT" = "kcm1" ]; then \
      grep -q 'KCM1 & KCM2 Payroll Readiness' /usr/share/nginx/html/static/js/main.*.js && \
      sed -i 's#<title>KoreNet VIP Portal</title>#<title>KCM1 | Monetary Operations Platform</title>#' /usr/share/nginx/html/index.html && \
      sed -i 's#content="KoreNet VIP Portal - Secure vault management and user profiles for VIP users"#content="KCM1 monetary operations and payroll readiness platform"#' /usr/share/nginx/html/index.html && \
      grep -q 'content="KCM1 monetary operations and payroll readiness platform"' /usr/share/nginx/html/index.html && \
      printf 'kcm1\n' > /usr/share/nginx/html/kcm1-build-identity; \
    fi

# Expose port 80
EXPOSE 80

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget --quiet --tries=1 --spider http://localhost/health || exit 1

# Start nginx
CMD ["nginx", "-g", "daemon off;"]
