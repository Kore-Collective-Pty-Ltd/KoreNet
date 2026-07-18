# Fetch secrets from Kubernetes, set as process env vars, then run the live settlement scripts
try {
    Write-Output "Fetching korevault-secrets from cluster..."
    $raw = kubectl get secret korevault-secrets -n korenet -o json 2>$null
    if (-not $raw) { throw "Failed to read korevault-secrets from cluster" }

    $obj = $raw | ConvertFrom-Json

    if ($obj.data.'hmac-key') {
        $hkb = $obj.data.'hmac-key'
        $hk = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($hkb))
        $env:KORE_LICK_HMAC_KEY = $hk
        Write-Output "KORE_LICK_HMAC_KEY=SET"
    } else {
        Write-Output "KORE_LICK_HMAC_KEY=NOT_FOUND"
    }

    if ($obj.data.'jwt-secret') {
        $jb = $obj.data.'jwt-secret'
        $jt = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($jb))
        $env:JWT_BEARER = $jt
        Write-Output "JWT_BEARER=SET"
    } else {
        Write-Output "JWT_BEARER=NOT_FOUND"
    }

    # Run the 100B liquidity bridge transfer script
    Write-Output "\n== Running execute_100b_liquidity_bridge_to_hsbc_hk.py =="
    & "C:\\Users\\bryan\\AppData\\Local\\Programs\\Python\\Python313\\python.exe" "execute_100b_liquidity_bridge_to_hsbc_hk.py"
    $code1 = $LASTEXITCODE

    # Run the comprehensive settlement workflow
    Write-Output "\n== Running execute_comprehensive_settlement_workflow_with_iron_horse_kip.py =="
    & "C:\\Users\\bryan\\AppData\\Local\\Programs\\Python\\Python313\\python.exe" "execute_comprehensive_settlement_workflow_with_iron_horse_kip.py"
    $code2 = $LASTEXITCODE

    if ($code1 -eq 0 -and $code2 -eq 0) {
        Write-Output "\nAll scripts executed (exit codes: $code1, $code2)"
        exit 0
    } else {
        Write-Output "\nOne or more scripts failed (exit codes: $code1, $code2)"
        exit 1
    }
} catch {
    Write-Output "ERROR: $_"
    exit 2
}
