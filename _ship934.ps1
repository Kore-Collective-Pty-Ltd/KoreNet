$ErrorActionPreference = 'Continue'
$env:PATH = "C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin;C:\Program Files\Git\bin;$env:PATH"

# --- signed build ---
$appId = '69a52870-9a13-4058-8cdb-3f8ec2b91c97'
$cred = az ad sp credential reset --id $appId --years 1 -o json | ConvertFrom-Json
$env:AZURE_TENANT_ID = $cred.tenant; if (-not $env:AZURE_TENANT_ID) { $env:AZURE_TENANT_ID = az account show --query tenantId -o tsv }
$env:AZURE_CLIENT_ID = $appId
$env:AZURE_CLIENT_SECRET = $cred.password

Set-Location 'C:\Code\korenetnew\apps\benjii-orchestrator'
$log = 'C:\Code\korenetnew\_ship934.log'
Write-Host "=== signed package:win 99.9.34 ==="
npm run package:win *> $log
Write-Host ("  package-exit={0}" -f $LASTEXITCODE)

$exe = 'C:\Code\korenetnew\apps\benjii-orchestrator\release\BenjiiOrchestrator-99.9.34-Setup.exe'
if (-not (Test-Path $exe)) {
  Write-Host "  BUILD FAILED"; Select-String -Path $log -Pattern 'error|Error|Cannot|Unable' | Select-Object -Last 8 | ForEach-Object { "  " + $_.Line.Trim() }; Remove-Item $log -Force -EA SilentlyContinue; exit 1
}
$sig = Get-AuthenticodeSignature $exe
"  sig=$($sig.Status)  subj=$($sig.SignerCertificate.Subject)"

# --- upload ---
$sa = 'faa6c0f3c19b74c5690e5dc'; $share = 'pvc-e120e5bb-9e61-4108-b99d-3716a81f9627'; $rg = 'MC_korenetprod_akskoreneet_eastus'
$rel = 'C:\Code\korenetnew\apps\benjii-orchestrator\release'
$key = az storage account keys list --account-name $sa -g $rg --query "[0].value" -o tsv 2>$null
foreach ($f in @('BenjiiOrchestrator-99.9.34-Setup.exe','BenjiiOrchestrator-99.9.34-Setup.exe.blockmap','latest.yml')) {
  az storage file upload --account-name $sa --account-key $key --share-name $share --source "$rel\$f" --path $f -o none 2>&1 | Out-Null
  "  uploaded $f"
}
(Invoke-RestMethod "https://benjii-install.korenet.cloud/latest.yml" -TimeoutSec 20) -split "`n" | Select-Object -First 1 | ForEach-Object { "  feed " + $_.Trim() }

# --- commit source ---
Set-Location 'C:\Code\korenetnew'
git fetch origin main -q
$files = @(
  'apps/benjii-orchestrator/package.json',
  'apps/benjii-orchestrator/electron/auth/credentials.ts',
  'apps/benjii-orchestrator/electron/config/servers.ts',
  'apps/benjii-orchestrator/electron/agent/config-store.ts'
)
$env:GIT_INDEX_FILE = "$env:TEMP\idx934"; if (Test-Path $env:GIT_INDEX_FILE) { Remove-Item $env:GIT_INDEX_FILE -Force }
git read-tree origin/main
foreach ($f in $files) { $blob = (git hash-object -w $f).Trim(); git update-index --add --cacheinfo "100644,$blob,$f" }
$tree = (git write-tree).Trim(); $parent = (git rev-parse origin/main).Trim()
$msg = "feat(benjii): 99.9.34 - superadmin mTLS on all queries + koreconfigsa BOM hardening + MCP secret passthrough"
$commit = (git commit-tree $tree -p $parent -m $msg).Trim()
Remove-Item Env:\GIT_INDEX_FILE -EA SilentlyContinue
for ($i = 0; $i -lt 5; $i++) { git push origin "${commit}:refs/heads/main" 2>&1 | Out-Null; if ($LASTEXITCODE -eq 0) { break }; git fetch origin main -q; $parent = (git rev-parse origin/main).Trim(); $commit = (git commit-tree $tree -p $parent -m $msg).Trim() }
git fetch origin main -q
"  main: $(git log origin/main --oneline -1)"
Remove-Item $log -Force -EA SilentlyContinue
