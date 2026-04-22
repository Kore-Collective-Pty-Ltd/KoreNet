# swift.korenet.cloud — canonical ingress

Before this fix, `swift.korenet.cloud` resolved to an orphan IP (`4.157.37.241`, not in any Azure subscription we control) via the wildcard `*.korenet.cloud` A record, AND five Kubernetes ingresses were simultaneously claiming the host, with nginx-ingress picking one whose backend had **zero endpoints** — producing a hard 503 for every request.

## Root cause

1. **DNS**: `*.korenet.cloud` wildcard pointed to `4.157.37.241`. No specific A record for `swift` existed, so it fell through to the dead wildcard.
2. **Ingress conflict**: five ingresses claimed `swift.korenet.cloud`:

   | ns        | name                                 | backend (service)                          | endpoints | correct? |
   | --------- | ------------------------------------ | ------------------------------------------ | --------- | -------- |
   | `korenet` | `korenet-akskoreneet-koreswiftnet`   | `korenet-akskoreneet-koreswiftnet:80`      | **0**     | no       |
   | `default` | `korenet-koreswiftnet`               | `korenet-koreswiftnet:80`                  | ok        | no       |
   | `default` | `swift-dashboard`                    | `korenet-korenet-api:8080`                 | ok        | no       |
   | `korenet` | `swift-dashboard`                    | `korenet-korenet-api:8080`                 | ok        | no       |
   | `default` | `swift-gateway` (this file)          | `swift-gateway:8080`                       | ok        | **yes**  |

   The `korenet-akskoreneet-koreswiftnet` ingress was the oldest, so nginx selected it — and it had no backend pods, producing 503.

## Fix applied (live + codified)

1. Created A record `swift.korenet.cloud` → `52.226.139.55` (the nginx-ingress LB that serves every other `*.korenet.cloud` host) in the `korenet.cloud` DNS zone (`korenetprod` RG).
2. Applied this canonical Ingress (`default/swift-gateway`) — routes `swift.korenet.cloud` → `svc/swift-gateway:8080` in `default` ns, terminating TLS with `wildcardcloudcert`.
3. Stripped `swift.korenet.cloud` from the four conflicting ingresses:
   - `korenet/korenet-akskoreneet-koreswiftnet` — now only `swiftnet.korenet.cloud`
   - `default/korenet-koreswiftnet` — now only `swiftnet.korenet.cloud`
   - `default/swift-dashboard` — moved to `swift-dashboard.korenet.cloud`
   - `korenet/swift-dashboard` — moved to `swift-dashboard.korenet.cloud`

## Verification

```
$ curl -sk -H 'Host: swift.korenet.cloud' https://52.226.139.55/health
{"status":"healthy","module":"KoreSwiftNet","version":"7.7.7","state":"omega-celestial-sovereign"}

$ for i in 1 2 3 4 5; do
    curl -sk -o /dev/null -w "HTTP %{http_code}\n" -H 'Host: swift.korenet.cloud' https://52.226.139.55/health
  done
HTTP 200
HTTP 200
HTTP 200
HTTP 200
HTTP 200
```

## Known follow-ups

- The four conflicting ingresses were patched directly against the cluster. Three of them carry `app.kubernetes.io/managed-by: Helm` labels, so the next helm upgrade of those charts will re-add the `swift.korenet.cloud` host unless the chart values are updated. To persist the fix through helm upgrades, strip the `swift.korenet.cloud` host from:
  - `Infrastructure/helm/korenet-umbrella/charts/koreswiftnet/values.yaml` (ingress.hosts)
  - `Infrastructure/helm/korenet-umbrella/charts/swift-dashboard/values.yaml` (ingress.hosts)
  - (and any analogous `korenet-akskoreneet-*` helmfile-style overlay)
- The wildcard `*.korenet.cloud` A record still points at the orphan `4.157.37.241`. Anything else that doesn't have a specific A record will resolve to that dead IP. Recommend either (a) updating the wildcard to `52.226.139.55`, or (b) attaching the detached static `korenet-loadbalancer-ip` (172.191.137.241) to the nginx-ingress LoadBalancer per the "static/locked 241 IP" policy, then pointing the wildcard at that.

Apply:

```
kubectl apply -f korenet_infrastructure/networking/swift_ingress/swift-gateway-ingress.yaml
```
