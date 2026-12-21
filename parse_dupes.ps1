$t = [System.IO.File]::ReadAllLines("$env:TEMP\kn3.yaml")
$dep = $null
$envs = [System.Collections.Generic.List[string]]::new()
$out = [System.Collections.Generic.List[string]]::new()
$seenDep = $false

foreach ($l in $t) {
    if ($l -eq 'kind: Deployment') { $seenDep = $true; $dep = $null }
    if ($seenDep -and $dep -eq $null -and $l -match '^\s{2}name: (\S+)$') { $dep = $Matches[1] }
    # env items are at 12 spaces indent
    if ($dep -and $l -match '^\s{12}- name: (.+)$') { [void]$envs.Add($Matches[1].Trim()) }
    if ($l -eq '---') {
        if ($dep) {
            $g = $envs | Group-Object | Where-Object { $_.Count -gt 1 }
            if ($g) { [void]$out.Add("$dep : $($g.Name -join ', ')") }
        }
        $dep = $null; $seenDep = $false; $envs.Clear()
    }
}
$out | Sort-Object
