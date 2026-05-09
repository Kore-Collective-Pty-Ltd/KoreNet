$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
$v = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes('KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade'))
$j = '{"data":{"jwt-secret":"' + $v + '"}}'
[System.IO.File]::WriteAllText('C:\Code\KoreNet\KoreNet\_jwt_patch.json', $j)
$result = & $k patch secret korenet-secrets -n default --type merge --patch-file 'C:\Code\KoreNet\KoreNet\_jwt_patch.json' 2>&1
Write-Host "[RESULT] $result"
$verify = & $k get secret korenet-secrets -n default -o "jsonpath={.data.jwt-secret}"
if ($verify) {
    $decoded = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($verify))
    Write-Host "[OK] jwt-secret: $decoded"
} else {
    Write-Host "[FAIL] jwt-secret missing"
}
