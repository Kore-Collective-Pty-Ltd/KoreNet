FROM golang:1.21-alpine AS builder
LABEL version="7.7.7"

WORKDIR /app

# Copy go mod files
COPY Infrastructure/supersonic-injector/go.mod Infrastructure/supersonic-injector/go.sum ./
RUN go mod download

# Copy source code
COPY Infrastructure/supersonic-injector/main.go .

# Build the binary
RUN CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -o supersonic-injector .

# Final stage
FROM alpine:latest

RUN apk --no-cache add ca-certificates

WORKDIR /root/

# Copy the binary from builder
COPY --from=builder /app/supersonic-injector .

# Expose webhook port
EXPOSE 8443

CMD ["./supersonic-injector"]
