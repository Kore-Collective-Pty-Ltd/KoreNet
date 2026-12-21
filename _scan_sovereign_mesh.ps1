$ErrorActionPreference = 'SilentlyContinue'
$pattern = 'mcp|kors|koreops|kore-ops|gbcc|sentinel|watchdog|mesh|runbook|pnr|hachiko|koreorch|orchestrator'
$nsList = kubectl get ns -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' 2>$null
foreach ($n in $nsList) {
  $hits = kubectl get deploy,statefulset,daemonset -n $n -o wide 2>$null | Select-String -Pattern $pattern
  if ($hits) {
    Write-Output "==== NAMESPACE: $n ===="
    $hits | ForEach-Object { $_.Line }
    Write-Output ""
  }
}
