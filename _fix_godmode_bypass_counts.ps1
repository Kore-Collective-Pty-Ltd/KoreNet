param([switch]$Apply)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

# A GodMode bypass is not a completed phase. Two shapes reach the increment:
#   catch (Exception ex) when (godMode) { ...; phases.Add("X:BYPASSED_GODMODE"); completedPhases++; }
#   catch (Exception ex)               { ...; if (!godMode) throw; ...;          completedPhases++; }
$rxDecl = [regex]'(?m)^([ \t]*)int completedPhases = 0;'
$rxBypass = [regex]'(?m)^([ \t]*(?:phases\.Add\("(?:UV_PIPELINE|QUANTUM_HANDSHAKE|LICK_VARIANTS|TX_STORE):BYPASSED_GODMODE"\);|if \(!godMode\) throw;))(\r?\n)([ \t]*)completedPhases\+\+;'
$rxAudit = [regex]'completedPhases, totalPhases = 4, phases,'
$rxPayload = [regex]'payload = new \{ orchId, entityId, actor, completedPhases, totalPhases = 4, phases, godMode, sovereignOverride \}'

$files = Get-ChildItem -Path (Join-Path $root 'Common.Fabric') -Filter *.cs -Recurse |
    Where-Object { (Get-Content $_.FullName -Raw) -match 'ExecuteComprehensiveGlobalOrchestrationAsync' }

$report = @()
foreach ($f in $files) {
    $bytes = [System.IO.File]::ReadAllBytes($f.FullName)
    # Not all these sources are valid UTF-8; latin-1 maps bytes 1:1 so the round-trip is exact.
    $text = [System.Text.Encoding]::Latin1.GetString($bytes)
    if (-not [System.Linq.Enumerable]::SequenceEqual([byte[]][System.Text.Encoding]::Latin1.GetBytes($text), [byte[]]$bytes)) {
        throw "$($f.Name) : latin-1 round-trip not byte-exact"
    }

    $rel = $f.FullName.Substring($root.Length + 1).Replace('\', '/')
    $already = $text -match 'int bypassedPhases = 0;'
    $nDecl = $rxDecl.Matches($text).Count
    $nByp = $rxBypass.Matches($text).Count
    $nAudit = $rxAudit.Matches($text).Count

    $report += [pscustomobject]@{ File = $rel; Already = $already; Decl = $nDecl; Bypass = $nByp; Audit = $nAudit }

    if (-not $Apply -or $already) { continue }
    if ($nDecl -lt 1) { throw "$rel : no completedPhases declaration" }
    if ($nByp -lt 1) { throw "$rel : no bypass increment found" }

    $nl = if ($text -match "`r`n") { "`r`n" } else { "`n" }
    # decl/audit can appear once per orchestration method, so replace every occurrence.
    $new = $rxDecl.Replace($text, { param($m) "$($m.Groups[1].Value)int completedPhases = 0;$nl$($m.Groups[1].Value)int bypassedPhases = 0;" })
    $new = $rxBypass.Replace($new, '$1$2$3bypassedPhases++;')
    $new = $rxAudit.Replace($new, 'completedPhases, bypassedPhases, totalPhases = 4, phases,')
    $new = $rxPayload.Replace($new, 'payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride }')

    if ($new -ne $text) {
        [System.IO.File]::WriteAllBytes($f.FullName, [System.Text.Encoding]::Latin1.GetBytes($new))
    }
}

$report | Group-Object { "decl=$($_.Decl) bypass=$($_.Bypass) audit=$($_.Audit) already=$($_.Already)" } |
    ForEach-Object { "{0}  x{1}" -f $_.Name, $_.Count }
[pscustomobject]@{
    Files        = $report.Count
    AlreadyFixed = @($report | Where-Object Already).Count
    NoBypassSite = @($report | Where-Object { -not $_.Already -and $_.Bypass -lt 1 }).Count
} | ConvertTo-Json
