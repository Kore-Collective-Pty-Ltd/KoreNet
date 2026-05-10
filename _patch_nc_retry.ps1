$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "default"
$tmp = "C:\Code\KoreNet\KoreNet\_nc_patch_retry.json"

function Patch-Deployment($name) {
    Write-Host "Patching: $name"
    # Fetch fresh copy
    $rawJson = & $kubectl get deployment $name -n $ns -o json 2>&1 | Out-String
    $dep = $rawJson | ConvertFrom-Json
    
    $modified = $false
    foreach ($c in $dep.spec.template.spec.containers) {
        if ($c.args) {
            for ($i = 0; $i -lt $c.args.Count; $i++) {
                if ($c.args[$i] -match "nc -lk -p 80\b") {
                    $c.args[$i] = $c.args[$i] -replace "nc -lk -p 80\b", "nc -lk -p 8080"
                    $modified = $true
                }
            }
        }
    }
    
    if (-not $modified) {
        Write-Host "  SKIP: already patched"
        return
    }
    
    $dep | ConvertTo-Json -Depth 50 | Set-Content -Path $tmp -Encoding UTF8
    $result = & $kubectl apply -f $tmp 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK"
    } else {
        Write-Host "  FAILED: $result"
    }
}

Patch-Deployment "korenet-escrow"
Patch-Deployment "korenet-korefleet"

Remove-Item $tmp -ErrorAction SilentlyContinue

# Also check koremesh image
Write-Host ""
Write-Host "=== koremesh ACR tags ==="
& "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd" acr repository show-tags --name korenetsacr --repository korenet-koremesh --orderby time_desc --output tsv 2>&1 | Select-Object -First 5
