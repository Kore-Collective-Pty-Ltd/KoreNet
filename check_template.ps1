$t = [System.IO.File]::ReadAllLines("$env:TEMP\kn2.yaml")

# Find an env: section in a deployment - check indentation
for ($i = 25000; $i -lt [Math]::Min(30000, $t.Count); $i++) {
    if ($t[$i] -match '^\s+env:$') {
        Write-Host "env: at line $i, indent=$($t[$i].Length - $t[$i].TrimStart().Length)"
        for ($j = $i; $j -le [Math]::Min($t.Count-1, $i+8); $j++) {
            Write-Host "$j`: '$($t[$j])'"
        }
        break
    }
}
