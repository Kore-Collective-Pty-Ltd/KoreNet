$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"
$ns = "default"
$tmp = "C:\Code\KoreNet\KoreNet\_nc_clear_tmp.json"

function Clear-StubCommand($name) {
    Write-Host "Clearing stub command from: $name"
    $raw = & $kubectl get deployment $name -n $ns -o json 2>&1 | Out-String
    $dep = $raw | ConvertFrom-Json
    
    foreach ($c in $dep.spec.template.spec.containers) {
        $argStr = $c.args -join " "
        if ($argStr -match "nc -lk") {
            # Remove the command and args override - let the image ENTRYPOINT run
            $c.PSObject.Properties.Remove('command')
            $c.PSObject.Properties.Remove('args')
            Write-Host "  Cleared command/args from container: $($c.name)"
        }
    }
    
    $dep | ConvertTo-Json -Depth 50 | Set-Content -Path $tmp -Encoding UTF8
    $result = & $kubectl apply -f $tmp 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  OK: $name patched"
    } else {
        Write-Host "  FAILED: $result"
    }
}

Clear-StubCommand "korenet-accounts-orchestrator"
Clear-StubCommand "korenet-escrow"

Remove-Item $tmp -ErrorAction SilentlyContinue
Write-Host "Done."
