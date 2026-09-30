#!/usr/bin/env pwsh
# port-forward-mcp.ps1
# Forward all 4 MCP server services to localhost so VS Code mcp.json can reach them.
#
# Usage:
<<<<<<< Updated upstream
#   .\Scripts\port-forward-mcp.ps1
=======
#   .\scripts\port-forward-mcp.ps1
>>>>>>> Stashed changes
#
# Local ports mapped:
#   korenet-mcp    -> localhost:9091  (svc/mcp-korenet-svc)
#   eventbus-mcp   -> localhost:9092  (svc/mcp-eventbus-svc)
#   graph-mcp      -> localhost:9093  (svc/mcp-graph-svc)
#   runbook-mcp    -> localhost:9094  (svc/mcp-runbook-executor)
#
# Press Ctrl+C to stop all forwarders.

$kubectl = "C:\Program Files\Docker\Docker\resources\bin\kubectl.exe"
if (-not (Test-Path $kubectl)) {
    $cmd = Get-Command kubectl -ErrorAction SilentlyContinue
    if ($cmd) {
        $kubectl = $cmd.Source
    }
}

if (-not (Test-Path $kubectl)) {
    throw "kubectl executable not found. Install kubectl or add it to PATH."
}
$ns = "korenet-copilot"

$forwards = @(
    @{ local = 9091; svc = "mcp-korenet-svc";          label = "korenet-mcp" },
    @{ local = 9092; svc = "mcp-eventbus-svc";         label = "eventbus-mcp" },
    @{ local = 9093; svc = "mcp-graph-svc";            label = "graph-mcp" },
    @{ local = 9094; svc = "mcp-runbook-executor"; label = "runbook-mcp" }
)

$jobs = @()
foreach ($fwd in $forwards) {
    Write-Host "Starting port-forward: $($fwd.label)  localhost:$($fwd.local) -> svc/$($fwd.svc):8080"
    $job = Start-Job -ScriptBlock {
        param($kubectl, $ns, $local, $svc)
        & $kubectl port-forward "svc/$svc" "${local}:8080" -n $ns
    } -ArgumentList $kubectl, $ns, $fwd.local, $fwd.svc
    $jobs += $job
}

Write-Host ""
Write-Host "All port-forwards active. Open VS Code MCP panel to connect."
Write-Host "Press Ctrl+C to stop..."

try {
    while ($true) {
        Start-Sleep -Seconds 5
        foreach ($job in $jobs) {
            if ($job.State -eq 'Failed') {
                Write-Warning "Job $($job.Id) failed. Check: Receive-Job -Id $($job.Id)"
            }
        }
    }
} finally {
    Write-Host "Stopping port-forwards..."
    $jobs | Stop-Job
    $jobs | Remove-Job
    Write-Host "Done."
}
