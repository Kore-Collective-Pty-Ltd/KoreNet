# Build stage
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.30"
WORKDIR /src

# Copy project files and restore dependencies
# Destination must mirror the on-disk Core/ layout so the csproj ProjectReference
# resolves identically for local, solution and container builds (matches API/Dockerfile).
COPY Core/Sentinel.Core.csproj Core/
COPY Web/SentinelWebApp.csproj Web/
RUN dotnet restore Web/SentinelWebApp.csproj

# Copy source code and build
COPY Core/ Core/
COPY Web/ Web/
WORKDIR /src/Web
RUN dotnet build -c Release -o /app/build

# Publish stage
FROM build AS publish
WORKDIR /src/Web
RUN dotnet publish -c Release -o /app/publish /p:UseAppHost=false

# Runtime stage
FROM nginx:1.27-alpine AS final
WORKDIR /usr/share/nginx/html

# Install security updates
RUN apk update && apk upgrade && apk add --no-cache \
    ca-certificates \
    && rm -rf /var/cache/apk/*

# Copy published app
COPY --from=publish /app/publish/wwwroot .

# Copy nginx configuration
COPY Web/nginx.conf /etc/nginx/conf.d/default.conf

# Create non-root user
RUN addgroup -g 1001 -S appgroup && \
    adduser -S appuser -u 1001 -G appgroup

# Set ownership and permissions
RUN chown -R appuser:appgroup /usr/share/nginx/html && \
    chown -R appuser:appgroup /var/cache/nginx && \
    chown -R appuser:appgroup /var/log/nginx && \
    chown -R appuser:appgroup /etc/nginx/conf.d && \
    touch /var/run/nginx.pid && \
    chown -R appuser:appgroup /var/run/nginx.pid

# Switch to non-root user
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider ${HEALTH_CHECK_URL:-http://localhost:8080/health} || exit 1

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
