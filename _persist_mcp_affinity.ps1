# Idempotent persistence of nginx cookie session-affinity onto MCP ingress
# definitions. For every Ingress annotation block that carries the
# `korenet.cloud/integration-boundary:` anchor but does NOT already declare an
# `nginx.ingress.kubernetes.io/affinity` annotation, insert the 7 fleet-standard
# affinity annotations immediately after the anchor line (matching indentation).
# Safe to re-run: blocks that already have affinity are skipped.
$ErrorActionPreference = 'Stop'

$files = @(
  'deploy/k8s/mcp-ingresses.yaml',
  'deploy/k8s/mcp-readonly-fleet.yaml',
  'deploy/k8s/mcp-extras-fleet.yaml',
  'deploy/k8s/mcp-brain-layer.yaml',
  'deploy/k8s/mcp-enterprise-operations.yaml',
  'deploy/k8s/mcp-eventgrid.yaml',
  'deploy/k8s/mcp-servicebus.yaml',
  'deploy/k8s/mcp-suite-products.yaml',
  'deploy/k8s/mcp-workiq.yaml',
  'deploy/k8s/mcp-golive-ingress.yaml'
)

$affKeys = @(
  'nginx.ingress.kubernetes.io/affinity: cookie',
  'nginx.ingress.kubernetes.io/affinity-mode: persistent',
  'nginx.ingress.kubernetes.io/session-cookie-name: KORENET_AFFINITY',
  'nginx.ingress.kubernetes.io/session-cookie-expires: "28800"',
  'nginx.ingress.kubernetes.io/session-cookie-max-age: "28800"',
  'nginx.ingress.kubernetes.io/session-cookie-path: /',
  'nginx.ingress.kubernetes.io/session-cookie-samesite: Lax'
)

foreach ($f in $files) {
  if (-not (Test-Path $f)) { Write-Output "SKIP (missing): $f"; continue }
  $lines = [System.Collections.Generic.List[string]](Get-Content $f)
  # Collect insertion points (indices of integration-boundary lines whose
  # enclosing annotation block lacks affinity).
  $inserts = @()
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match 'korenet\.cloud/integration-boundary:') {
      # Find enclosing block: back to nearest 'annotations:' , fwd to 'spec:'.
      $start = $i; while ($start -gt 0 -and $lines[$start] -notmatch '^\s*annotations:') { $start-- }
      $end = $i; while ($end -lt $lines.Count -and $lines[$end] -notmatch '^\s*spec:') { $end++ }
      $block = $lines[$start..$end] -join "`n"
      if ($block -notmatch 'nginx\.ingress\.kubernetes\.io/affinity') {
        $inserts += $i
      }
    }
  }
  if ($inserts.Count -eq 0) { Write-Output ("no-change: {0}" -f $f); continue }
  # Insert from bottom to top so indices stay valid.
  [array]::Reverse($inserts)
  foreach ($idx in $inserts) {
    $indent = ([regex]::Match($lines[$idx], '^(\s*)')).Groups[1].Value
    $block = $affKeys | ForEach-Object { $indent + $_ }
    $lines.InsertRange($idx + 1, [string[]]$block)
  }
  Set-Content -Path $f -Value $lines -NoNewline:$false
  Write-Output ("patched {0}: {1} ingress block(s)" -f $f, $inserts.Count)
}
