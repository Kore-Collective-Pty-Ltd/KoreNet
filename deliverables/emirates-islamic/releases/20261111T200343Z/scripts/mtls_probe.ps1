# EIB sandbox mTLS probe — real handshake, redacted output only.
param([string]$Cred = "$PSScriptRoot\..\credentials",
      [string]$Endpoint = "https://api-sandbox.korenet.cloud/v1/health")
Write-Output "== EIB mTLS sandbox probe =="
Write-Output "endpoint: $Endpoint"
& curl.exe -sS -o NUL -w "http_code=%{http_code} ssl_verify=%{ssl_verify_result} remote=%{remote_ip}:%{remote_port}`n" `
  --cacert "$Cred\mtls\ca\korenet-sandbox-issuing-ca.crt" `
  --cert   "$Cred\mtls\client\eib_client.crt" `
  --key    "$Cred\mtls\client\eib_client.key" `
  --tlsv1.3 --max-time 20 $Endpoint
& openssl x509 -in "$Cred\mtls\client\eib_client.crt" -noout -subject -issuer -dates
