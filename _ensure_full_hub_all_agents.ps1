# Ensure EVERY fleet agent grants the full hub (128) PLUS m365mcpserver so all hub/servers
# are visible + accessible + swappable (load-on-demand). Strictly additive & idempotent.
$ErrorActionPreference = 'Continue'
function Write-FileRetry([string]$path,[string[]]$content){
  for ($k=0;$k -lt 8;$k++){ try { Set-Content -LiteralPath $path -Value $content -Encoding utf8 -ErrorAction Stop; return $true } catch { [System.Threading.Thread]::Sleep(400) } }
  return $false
}
$hub = (Get-Content '.vscode/mcp.json' -Raw | ConvertFrom-Json).servers.PSObject.Properties.Name
$target = @($hub) + @('m365mcpserver') | Sort-Object -Unique   # 129 servers
$agents = Get-ChildItem '.github/agents/*.agent.md' | Sort-Object Name
$report = @()
foreach ($a in $agents) {
  $lines = [System.Collections.Generic.List[string]](Get-Content -LiteralPath $a.FullName)
  $raw = ($lines -join "`n")
  # servers already granted (inline 'srv/*' OR block '- mcp: srv')
  $missing = $target | Where-Object { -not ($raw -match [regex]::Escape("'$_/*'") -or $raw -match ("(?m)^\s*-\s*mcp:\s*"+[regex]::Escape($_)+"\s*$")) }
  if ($missing.Count -eq 0) { $report += "OK    $($a.Name)  (already complete)"; continue }
  # frontmatter + tools locate
  $fmStart=-1;$fmEnd=-1
  for ($i=0;$i -lt $lines.Count;$i++){ if ($lines[$i].Trim() -eq '---'){ if($fmStart -lt 0){$fmStart=$i}else{$fmEnd=$i;break} } }
  $tIdx=-1; for ($i=$fmStart+1;$i -lt $fmEnd;$i++){ if($lines[$i] -match '^tools:'){$tIdx=$i;break} }
  if ($tIdx -lt 0) { $report += "SKIP  $($a.Name) (no tools:)"; continue }
  $inline = $lines[$tIdx] -match '^\s*tools:\s*\['
  if ($inline) {
    $line=$lines[$tIdx]; $inner=$line.Substring($line.IndexOf('[')+1); $inner=$inner.Substring(0,$inner.LastIndexOf(']'))
    $entries = $inner -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }
    foreach ($s in $missing) { $entries += "'$s/*'" }
    $lines[$tIdx] = 'tools: [' + ($entries -join ', ') + ']'
  } else {
    $blockEnd=$fmEnd
    for ($i=$tIdx+1;$i -lt $fmEnd;$i++){ $l=$lines[$i]; if($l -match '^\s+' -or $l.Trim() -eq ''){continue}else{$blockEnd=$i;break} }
    $ins = New-Object System.Collections.Generic.List[string]
    $ins.Add('  # == LIVE PLATFORM VISIBILITY & INTERACTION (default): korenet.cloud + cluster + azure +')
    $ins.Add('  #    entra + microsoft365 + teams; full hub visible/accessible/swappable via tool_search.')
    $ins.Add('  #    Write/state-changing tools remain gated (confirmation phrase + PNR preflight). ==')
    foreach ($s in $missing) { $ins.Add("  - mcp: $s") }
    $lines.InsertRange($blockEnd, $ins)
  }
  if (Write-FileRetry $a.FullName $lines) { $report += "ADD   $($a.Name)  +$($missing.Count) ($($missing -join ','))" }
  else { $report += "LOCKED $($a.Name) (retry later)" }
}
$report | ForEach-Object { $_ }
"=== DONE: target=$($target.Count) servers across $($agents.Count) agents ==="
