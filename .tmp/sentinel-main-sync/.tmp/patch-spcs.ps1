$ClientId = "71ab2b92-a0c1-4c66-a3c7-868df99a822b"
$spcs = kubectl get SecretProviderClass -o jsonpath="{range .items[*]}{.metadata.name}{'\n'}{end}" 2>&1

Write-Host "Patching $($spcs.Count) SecretProviderClasses with userAssignedIdentityID=$ClientId"

foreach ($spc in $spcs) {
    $patch = @{
        spec = @{
            parameters = @{
                userAssignedIdentityID = $ClientId
            }
        }
    } | ConvertTo-Json -Compress
    
    $patchFile = ".tmp\spc-patch-$spc.json"
    $patch | Out-File -FilePath $patchFile -Encoding utf8 -Force
    
    $result = kubectl patch SecretProviderClass $spc --type merge --patch-file $patchFile 2>&1
    Write-Host "$spc -> $result"
}

Write-Host "Done patching SecretProviderClasses"
