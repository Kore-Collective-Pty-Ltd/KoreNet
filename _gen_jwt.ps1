# W26 credential scrub: JWT signing secret must come from the environment —
# never a literal. Fail closed when unset.
$secret = $env:KORENET_JWT_SECRET
if (-not $secret) { throw "KORENET_JWT_SECRET env var is required (W26 — no hardcoded fallback)" }
$secretBytes = [Text.Encoding]::UTF8.GetBytes($secret)
$now = [DateTimeOffset]::UtcNow
$exp = $now.AddHours(2).ToUnixTimeSeconds()
$iat = $now.ToUnixTimeSeconds()

$headerJson = '{"alg":"HS256","typ":"JWT"}'
$payloadJson = "{`"sub`":`"admin`",`"iss`":`"korenet.cloud`",`"aud`":`"api.korenet.cloud`",`"role`":`"Admin`",`"iat`":$iat,`"exp`":$exp}"

$header = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($headerJson)).TrimEnd('=').Replace('+','-').Replace('/','_')
$payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($payloadJson)).TrimEnd('=').Replace('+','-').Replace('/','_')

$sigInput = "$header.$payload"
$hmac = New-Object System.Security.Cryptography.HMACSHA256
$hmac.Key = $secretBytes
$sig = [Convert]::ToBase64String($hmac.ComputeHash([Text.Encoding]::UTF8.GetBytes($sigInput))).TrimEnd('=').Replace('+','-').Replace('/','_')

$token = "$sigInput.$sig"
Write-Host $token
