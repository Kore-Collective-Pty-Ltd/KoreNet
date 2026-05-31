# Fix script for all deployment.yaml envFrom indentation bugs across KoreNet umbrella charts
# Bug A: literal "        - configMapRef:" (8sp dash) → needs 10sp + name 12sp→14sp
# Bug B: "{{- toYaml . | nindent 8 }}" inside envFrom block → needs nindent 10

$cp = 'C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella\charts'
$fixedA = 0
$fixedB = 0
$errors = @()

foreach ($f in Get-ChildItem -Path $cp -Recurse -Filter 'deployment.yaml') {
    try {
        $c = [IO.File]::ReadAllText($f.FullName)
        $changed = $false

        # Bug A fix: literal 8sp "- configMapRef:" for topology-hydration and uv-hydration
        # These are always in pairs. Fix the dash indent AND the name indent.
        if ($c -match '(?m)^        - configMapRef:\r?\n            name: korenet-topology-hydration') {
            $c = $c -replace '(?m)^        - configMapRef:\r?\n            name: korenet-topology-hydration', "          - configMapRef:`r`n              name: korenet-topology-hydration"
            $c = $c -replace '(?m)^        - configMapRef:\r?\n            name: korenet-uv-hydration', "          - configMapRef:`r`n              name: korenet-uv-hydration"
            $changed = $true
            $fixedA++
        }

        # Bug B fix: nindent 8 inside envFrom block (should be nindent 10)
        # Pattern: "envFrom:\n        {{- toYaml . | nindent 8 }}"
        if ($c -match '(?m)^        envFrom:\r?\n        \{\{- toYaml \. \| nindent 8 \}\}') {
            $c = $c -replace '(        envFrom:\r?\n        \{\{- toYaml \. \| nindent )8(\}\})', '${1}10${2}'
            $changed = $true
            $fixedB++
        }

        # Bug B variant: envFrom using "{{- toYaml .Values.envFrom | nindent 8 }}"
        if ($c -match '(?m)nindent 8 \}\}\r?\n        \{\{- end \}\}' -and $c -match 'envFrom:') {
            # Only fix nindent 8 -> 10 inside envFrom context
            $c = $c -replace '(envFrom:[\s\S]{0,60}nindent )8', '${1}10'
            $changed = $true
            $fixedB++
        }

        if ($changed) {
            [IO.File]::WriteAllText($f.FullName, $c)
        }
    } catch {
        $errors += "$($f.FullName): $_"
    }
}

Write-Host "Fixed Bug A (literal 8sp configMapRef): $fixedA"
Write-Host "Fixed Bug B (nindent 8 in envFrom): $fixedB"
Write-Host "Errors: $($errors.Count)"
if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Host "  ERROR: $_" } }
