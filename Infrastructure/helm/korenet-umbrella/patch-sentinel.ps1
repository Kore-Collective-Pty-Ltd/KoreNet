# patch-sentinel.ps1
# Injects sentinel ConfigMap volumeMount + volume into all deployment.yaml files.
# Run from: C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella
#
# Tiers (priority order):
#   1. AlreadyPatched  – skip
#   2. ManualSkip      – skip (acquisition-bond, korechain-validators, apikoremesh)
#   3. WithGuard       – restructure {{- with .Values.volumeMounts/volumes}} blocks
#   4. LitFlush        – literal 6sp-flush volumes (admin-portal, korecard*, etc.)
#   5. HasVM-10sp      – volumeMounts at 10sp key, entries at 12sp
#   6. HasVM-8sp       – volumeMounts at 8sp key, entries at 10sp
#   7. NoVM-10sp       – no volumeMounts, livenessProbe at 10sp
#   8. NoVM-8sp        – no volumeMounts, livenessProbe at 8sp
#   9. OtherNoVM       – resources-nindent pattern, no liveness
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = "C:\Code\KoreNetFinal\KoreNet\Infrastructure\helm\KoreNet-umbrella"
$skip = @("acquisition-bond","korechain-validators","apikoremesh")

# volumeMount ITEMS (to inject after an existing volumeMounts: key)
$vm12item = "            - name: sentinel-config`n              mountPath: /config/sentinel`n              readOnly: true"
$vm10item = "          - name: sentinel-config`n            mountPath: /config/sentinel`n            readOnly: true"
$vm8item  = "        - name: sentinel-config`n          mountPath: /config/sentinel`n          readOnly: true"

# FULL volumeMounts blocks (key+entry) for noVM charts
$vm10full = "          volumeMounts:`n            - name: sentinel-config`n              mountPath: /config/sentinel`n              readOnly: true"
$vm8full  = "        volumeMounts:`n          - name: sentinel-config`n            mountPath: /config/sentinel`n            readOnly: true"

# volume ENTRIES
$volEntry8 = "        - name: sentinel-config`n          configMap:`n            name: korenet-sentinel-yaml"
$volEntry6 = "      - name: sentinel-config`n        configMap:`n          name: korenet-sentinel-yaml"
$volFull   = "      volumes:`n        - name: sentinel-config`n          configMap:`n            name: korenet-sentinel-yaml"

# withGuard combined replacement block (volumeMounts+volumes in one shot)
$wgReplace = "        volumeMounts:`n          - name: sentinel-config`n            mountPath: /config/sentinel`n            readOnly: true`n          {{- with .Values.volumeMounts }}`n          {{- toYaml . | nindent 10 }}`n          {{- end }}`n      volumes:`n        - name: sentinel-config`n          configMap:`n            name: korenet-sentinel-yaml`n        {{- with .Values.volumes }}`n        {{- toYaml . | nindent 8 }}`n        {{- end }}"

function Append-Volumes($content) {
    if ($content -match "(?m)^---") {
        return [regex]::Replace($content, "(?m)^---", "$volFull`n---", 1)
    } else {
        return $content.TrimEnd() + "`n$volFull"
    }
}

$all = Get-ChildItem "$root\charts" -Recurse -Filter "deployment.yaml"
$cnt = @{ok=0;skip=0;patched=0;wg=0;lf1=0;lf2=0;hv10=0;hv8=0;nv10=0;nv8=0;other=0;unhandled=0}
$unhandledNames = @()

foreach ($f in $all) {
    $name = $f.Directory.Parent.Name
    $c = [System.IO.File]::ReadAllText($f.FullName)

    # Tier 1: Already patched
    if ($c -match "sentinel-config") { $cnt.ok++; continue }

    # Tier 2: Manual skip
    if ($skip -contains $name) { $cnt.skip++; continue }

    # Tier 3: withGuard
    $wgPat = "        \{\{-? with \.Values\.volumeMounts \}\}`r?`n        volumeMounts:`r?`n          \{\{-? toYaml \. \| nindent 10 \}\}`r?`n        \{\{-? end \}\}`r?`n      \{\{-? with \.Values\.volumes \}\}`r?`n      volumes:`r?`n        \{\{-? toYaml \. \| nindent 8 \}\}`r?`n      \{\{-? end \}\}"
    if ([regex]::IsMatch($c, $wgPat)) {
        $c = [regex]::Replace($c, $wgPat, $wgReplace, 1)
        [System.IO.File]::WriteAllText($f.FullName, $c); $cnt.wg++; continue
    }

    # Tier 4: LitFlush — 6sp flush volumes (e.g., admin-portal, korecardorchestrator)
    if ($c -match "(?m)^      volumes:`r?`n      - name:") {
        $c = [regex]::Replace($c, "(?m)^(      volumes:)", "`$1`n$volEntry6", 1)
        if ($c -match "(?m)^        volumeMounts:`r?`n          - name:") {
            $c = [regex]::Replace($c, "(?m)^(        volumeMounts:)", "`$1`n$vm10item", 1)
            $cnt.lf1++
        } elseif ($c -match "(?m)^        volumeMounts:`r?`n        - name:") {
            $c = [regex]::Replace($c, "(?m)^(        volumeMounts:)", "`$1`n$vm8item", 1)
            $cnt.lf2++
        } else {
            Write-Warning "[$name] LitFlush: no matching VM tier"
            $unhandledNames += $name; $cnt.unhandled++; continue
        }
        [System.IO.File]::WriteAllText($f.FullName, $c); continue
    }

    # Tier 5: HasVM-10sp — volumeMounts at 10sp key with 12sp entries
    if ($c -match "(?m)^          volumeMounts:`r?`n            - name:") {
        $c = [regex]::Replace($c, "(?m)^(          volumeMounts:)", "`$1`n$vm12item", 1)
        $c = [regex]::Replace($c, "(?m)^(      volumes:)", "`$1`n$volEntry8", 1)
        [System.IO.File]::WriteAllText($f.FullName, $c); $cnt.hv10++; continue
    }

    # Tier 6: HasVM-8sp — volumeMounts at 8sp key with 10sp entries
    if ($c -match "(?m)^        volumeMounts:`r?`n          - name:") {
        $c = [regex]::Replace($c, "(?m)^(        volumeMounts:)", "`$1`n$vm10item", 1)
        $c = [regex]::Replace($c, "(?m)^(      volumes:)", "`$1`n$volEntry8", 1)
        [System.IO.File]::WriteAllText($f.FullName, $c); $cnt.hv8++; continue
    }

    # Tier 7: NoVM-10sp
    if ($c -match "(?m)^          livenessProbe:") {
        $c = [regex]::Replace($c, "(?m)^(          livenessProbe:)", "$vm10full`n`$1", 1)
        $c = Append-Volumes $c
        [System.IO.File]::WriteAllText($f.FullName, $c); $cnt.nv10++; continue
    }

    # Tier 8: NoVM-8sp
    if ($c -match "(?m)^        livenessProbe:") {
        $c = [regex]::Replace($c, "(?m)^(        livenessProbe:)", "$vm8full`n`$1", 1)
        $c = Append-Volumes $c
        [System.IO.File]::WriteAllText($f.FullName, $c); $cnt.nv8++; continue
    }

    # Tier 9: Other+noVM (resources nindent, no livenessProbe)
    if ($c -match "(?m)^(\s+)\{\{-? toYaml \.Values\.resources \| nindent (\d+)") {
        $m = [regex]::Match($c, "(?m)^(\s+)\{\{-? toYaml \.Values\.resources \| nindent (\d+)")
        $nind = [int]$m.Groups[2].Value
        $vBlock = if ($nind -ge 12) { $vm10full } else { $vm8full }
        $esc = [regex]::Escape($m.Value)
        $c = [regex]::Replace($c, $esc, "$($m.Value)`n$vBlock", 1)
        $c = Append-Volumes $c
        [System.IO.File]::WriteAllText($f.FullName, $c); $cnt.other++; continue
    }

    # Unhandled
    Write-Warning "UNHANDLED: $name"
    $unhandledNames += $name; $cnt.unhandled++
}

"`n=== patch-sentinel COMPLETE ==="
$cnt.GetEnumerator() | Sort-Object Name | ForEach-Object { "  $($_.Key.PadRight(12)): $($_.Value)" }
if ($unhandledNames) { "`nUnhandled: $($unhandledNames -join ', ')" }
"`nCharts without sentinel-config after patch:"
$remain = $all | Where-Object { [IO.File]::ReadAllText($_.FullName) -notmatch "sentinel-config" }
"  Count: $($remain.Count)"
$remain | ForEach-Object { "  - $($_.Directory.Parent.Name)" }
