FROM golang:1.21-alpine AS build
LABEL version="7.7.7"
WORKDIR /src/SentinelCLI
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -ldflags="-s -w" -o /app/sentinelcli .

FROM gcr.io/distroless/static-debian12 AS final
LABEL version="7.7.7"
WORKDIR /app
COPY --from=build /app/sentinelcli .
ENV ASPNETCORE_ENVIRONMENT=Production
# Run as a health-check daemon: serve /health/live and /health/ready on :80
# using the built-in monitor serve command
ENTRYPOINT ["/app/sentinelcli", "monitor", "serve", "--port", "80"]
