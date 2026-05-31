param([switch]$DryRun)

$kubectl = "C:\Users\BryanMaiden\kubectl.exe"
$acr = "korenetsacr.azurecr.io"
$tag = "77.7.38"
$ns = "default"

# service-name -> deployment-name mapping (banking-portal is the only exception)
$map = @(
  # Batch 1
  @{svc="admin-portal";         deploy="admin-portal"},
  @{svc="aile-dashboard";       deploy="aile-dashboard"},
  @{svc="auth-dashboard";       deploy="auth-dashboard"},
  @{svc="bank-dashboard";       deploy="bank-dashboard"},
  @{svc="banking-portal";       deploy="korenet-banking"},
  @{svc="benjii-dashboard";     deploy="benjii-dashboard"},
  @{svc="command-dashboard";    deploy="command-dashboard"},
  @{svc="compliance-dashboard"; deploy="compliance-dashboard"},
  @{svc="crm-portal";           deploy="crm-portal"},
  @{svc="customer-portal";      deploy="customer-portal"},
  # Batch 2
  @{svc="dex-dashboard";        deploy="dex-dashboard"},
  @{svc="exchange-dashboard";   deploy="exchange-dashboard"},
  @{svc="gbcc-dashboard";       deploy="gbcc-dashboard"},
  @{svc="governance-dashboard"; deploy="governance-dashboard"},
  @{svc="irr-dashboard";        deploy="irr-dashboard"},
  @{svc="kip-dashboard";        deploy="kip-dashboard"},
  @{svc="ledger-dashboard";     deploy="ledger-dashboard"},
  @{svc="lick-dashboard";       deploy="lick-dashboard"},
  @{svc="ncd-portal";           deploy="ncd-portal"},
  @{svc="onboarding-portal";    deploy="onboarding-portal"},
  # Batch 3
  @{svc="one-dashboard";        deploy="one-dashboard"},
  @{svc="overdraft-dashboard";  deploy="overdraft-dashboard"},
  @{svc="sentinel-dashboard";   deploy="sentinel-dashboard"},
  @{svc="settlements-dashboard";deploy="settlements-dashboard"},
  @{svc="superadmin-dashboard"; deploy="superadmin-dashboard"},
  @{svc="swift-dashboard";      deploy="swift-dashboard"},
  @{svc="treasury-dashboard";   deploy="treasury-dashboard"},
  @{svc="vault-dashboard";      deploy="vault-dashboard"},
  @{svc="verification-portal";  deploy="verification-portal"}
)

$batchSize = 10
$total = $map.Count
$ok = 0; $fail = 0; $results = @()

for ($i = 0; $i -lt $total; $i += $batchSize) {
    $batch = $map[$i..([Math]::Min($i + $batchSize - 1, $total - 1))]
    $batchNum = [int]($i / $batchSize) + 1
    Write-Output ""
    Write-Output "=== Batch $batchNum ($($batch.Count) deployments) ==="

    # Get container names for all deployments in batch in parallel (background jobs)
    $jobs = $batch | ForEach-Object {
        $d = $_
        Start-Job -ScriptBlock {
            param($kubectl, $deploy, $ns, $svc, $acr, $tag, $DryRun)
            # Get first container name from deployment
            $container = & $kubectl get deployment $deploy -n $ns -o jsonpath="{.spec.template.spec.containers[0].name}" 2>&1
            if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($container)) {
                return @{deploy=$deploy; svc=$svc; status="ERROR"; msg="deployment not found or no container: $container"}
            }
            $newImage = "$acr/${svc}:$tag"
            if ($DryRun) {
                return @{deploy=$deploy; svc=$svc; status="DRYRUN"; msg="would set $container=$newImage"}
            }
            $out = & $kubectl set image deployment/$deploy -n $ns "${container}=${newImage}" 2>&1
            if ($LASTEXITCODE -eq 0) {
                return @{deploy=$deploy; svc=$svc; status="OK"; msg="$container=$newImage"}
            } else {
                return @{deploy=$deploy; svc=$svc; status="FAIL"; msg=$out}
            }
        } -ArgumentList $kubectl, $d.deploy, $ns, $d.svc, $acr, $tag, $DryRun.IsPresent
    }

    # Wait for all jobs in this batch and collect results
    $jobs | Wait-Job | Out-Null
    foreach ($job in $jobs) {
        $r = Receive-Job $job
        $results += $r
        $icon = if ($r.status -eq "OK" -or $r.status -eq "DRYRUN") { "+" } else { "!" }
        Write-Output "  $icon [$($r.status)] $($r.deploy) -> $($r.msg)"
        if ($r.status -eq "OK" -or $r.status -eq "DRYRUN") { $ok++ } else { $fail++ }
        Remove-Job $job
    }
}

Write-Output ""
Write-Output "=== Rollout Summary: $ok OK, $fail FAILED out of $total ==="
if ($fail -gt 0) {
    Write-Output "Failed deployments:"
    $results | Where-Object { $_.status -eq "FAIL" -or $_.status -eq "ERROR" } | ForEach-Object {
        Write-Output "  - $($_.deploy): $($_.msg)"
    }
    exit 1
}
