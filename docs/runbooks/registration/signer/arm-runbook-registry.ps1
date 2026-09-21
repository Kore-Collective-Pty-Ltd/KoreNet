#requires -Version 7
# arm-runbook-registry.ps1
# Provisions the runbook-executor trusted-authority registry k8s secret from the
# LOCAL validated public-key registry file, then rolls the executor.
# RUN THIS YOURSELF (sovereign operator action). It only creates a k8s secret
# from public-key material and restarts a deployment. It does NOT execute any
# runbook and does NOT touch payment/settlement state.
$ErrorActionPreference = 'Stop'
$env:PATH = "$env:USERPROFILE\.azure-kubelogin;$env:USERPROFILE\.azure-kubectl;" + $env:PATH

$ns   = 'korenet-copilot'
$name = 'korenet-trusted-authorities'
$file = 'C:\Users\BryanMaiden\OneDrive - Urban Hub\signer\trusted-authorities.json'

Write-Host "=== 0. sanity: registry file present + public-key-only ===" -ForegroundColor Cyan
if (-not (Test-Path $file)) { throw "registry file not found: $file" }
$raw = Get-Content $file -Raw
if ($raw -match 'PRIVATE KEY') { throw "ABORT: registry file contains a PRIVATE KEY - must be public keys only" }
if ($raw -match 'PASTE_AFTER_KEY_CREATE') { throw "ABORT: registry file still has the placeholder" }
$null = $raw | ConvertFrom-Json   # throws if not valid JSON
Write-Host "  OK - valid JSON, no private key, no placeholder"

Write-Host "=== 1. create/replace k8s secret (idempotent) ===" -ForegroundColor Cyan
kubectl create secret generic $name -n $ns --from-file=registry-json="$file" --dry-run=client -o yaml | kubectl apply -f -
if ($LASTEXITCODE -ne 0) { throw "secret apply failed (exit $LASTEXITCODE)" }

Write-Host "=== 2. verify secret exists ===" -ForegroundColor Cyan
kubectl get secret $name -n $ns
if ($LASTEXITCODE -ne 0) { throw "secret not present after apply (exit $LASTEXITCODE)" }

Write-Host "=== 3. roll the executor ===" -ForegroundColor Cyan
kubectl rollout restart deploy/mcp-runbook-executor -n $ns
kubectl rollout status deploy/mcp-runbook-executor -n $ns --timeout=180s

Write-Host "=== DONE. Tell the agent 'done' for read-only verification. ===" -ForegroundColor Green
