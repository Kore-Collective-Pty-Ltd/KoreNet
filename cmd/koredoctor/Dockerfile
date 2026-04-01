# koredoctor Repair API — multi-stage Go build
# Produces a minimal image that runs the koredoctor repair API on AKS (api.korenet.cloud)

FROM golang:1.21-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /bin/koredoctor ./cmd/koredoctor

# ── runtime ──────────────────────────────────────────────────────────────────
FROM gcr.io/distroless/static:nonroot
COPY --from=build /bin/koredoctor /koredoctor

EXPOSE 8080

ENTRYPOINT ["/koredoctor", "serve", "--listen", ":8080"]
