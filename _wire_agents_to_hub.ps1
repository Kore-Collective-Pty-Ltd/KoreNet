# Additively wire every fleet agent to the full MCP hub (load-on-demand).
# - Preserves EVERY existing grant entry (never removes/narrows) -> strictly additive.
# - Adds each hub server the agent is missing so tool_search can load it on demand.
# - Handles BOTH grant formats: inline array (tools: [ ... 'srv/*' ]) and
#   block list (tools:\n  - mcp: srv / - type: vscode).
# - Write/state-changing tools remain gated at call-time (confirmation phrase + PNR),
#   per .github/instructions/mcp-hub-load-on-demand.instructions.md.
$ErrorActionPreference = 'Continue'
function Write-FileRetry([string]$path,[string[]]$content){
  for ($k=0;$k -lt 8;$k++){
    try { Set-Content -LiteralPath $path -Value $content -Encoding utf8 -ErrorAction Stop; return $true }
    catch { [System.Threading.Thread]::Sleep(400) }
  }
  return $false
}
$hub = (Get-Content '.vscode/mcp.json' -Raw | ConvertFrom-Json).servers.PSObject.Properties.Name | Sort-Object
$agents = Get-ChildItem '.github/agents/*.agent.md' | Sort-Object Name
$report = @()
foreach ($a in $agents) {
  $lines = [System.Collections.Generic.List[string]](Get-Content -LiteralPath $a.FullName)
  # frontmatter bounds
  $fmStart = -1; $fmEnd = -1
  for ($i=0; $i -lt $lines.Count; $i++) { if ($lines[$i].Trim() -eq '---') { if ($fmStart -lt 0) { $fmStart=$i } else { $fmEnd=$i; break } } }
  if ($fmStart -lt 0 -or $fmEnd -lt 0) { $report += "SKIP  $($a.Name) (no frontmatter)"; continue }
  # find tools: line in frontmatter
  $tIdx = -1
  for ($i=$fmStart+1; $i -lt $fmEnd; $i++) { if ($lines[$i] -match '^tools:') { $tIdx=$i; break } }
  if ($tIdx -lt 0) { $report += "SKIP  $($a.Name) (no tools:)"; continue }

  $inline = $lines[$tIdx] -match '^\s*tools:\s*\['
  if ($inline) {
    # ---- inline array format ----
    $line = $lines[$tIdx]
    $inner = $line.Substring($line.IndexOf('[')+1); $inner = $inner.Substring(0,$inner.LastIndexOf(']'))
    $entries = $inner -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    $have = @{}; foreach ($e in $entries) { $have[$e] = $true }
    $added = @()
    foreach ($s in $hub) { $w = "'$s/*'"; if (-not $have.ContainsKey($w)) { $entries += $w; $added += $s } }
    $lines[$tIdx] = 'tools: [' + ($entries -join ', ') + ']'
    if (Write-FileRetry $a.FullName $lines) { $report += "INLINE $($a.Name)  +$($added.Count) servers" } else { $report += "LOCKED $($a.Name) (inline, retry later)" }
  } else {
    # ---- block list format: collect end of tools block + existing servers ----
    $blockEnd = $fmEnd  # default: end of frontmatter
    for ($i=$tIdx+1; $i -lt $fmEnd; $i++) {
      $l = $lines[$i]
      if ($l -match '^\s+' -or $l.Trim() -eq '' ) { continue }   # indented entry/comment/blank stays in block
      else { $blockEnd = $i; break }                              # first non-indented key ends the block
    }
    # existing servers granted via '- mcp: <server>'
    $have = @{}
    for ($i=$tIdx+1; $i -lt $blockEnd; $i++) { if ($lines[$i] -match '^\s*-\s*mcp:\s*([^\s#]+)') { $have[$matches[1]] = $true } }
    $missing = $hub | Where-Object { -not $have.ContainsKey($_) }
    if ($missing.Count -eq 0) { $report += "BLOCK  $($a.Name)  already complete"; continue }
    $ins = New-Object System.Collections.Generic.List[string]
    $ins.Add('  # -- MCP hub load-on-demand (additive): every hub server loadable via tool_search;')
    $ins.Add('  #    write/state-changing tools remain gated (confirmation phrase + PNR preflight). --')
    foreach ($s in $missing) { $ins.Add("  - mcp: $s") }
    # insert before blockEnd (which is either the closing --- or the next key)
    $lines.InsertRange($blockEnd, $ins)
    if (Write-FileRetry $a.FullName $lines) { $report += "BLOCK  $($a.Name)  +$($missing.Count) servers" } else { $report += "LOCKED $($a.Name) (block, retry later)" }
  }
}
$report | ForEach-Object { $_ }
"=== DONE: $($agents.Count) agents processed ==="
