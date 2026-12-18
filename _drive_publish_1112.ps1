param(
    [string]$Version = '111.1.2',
    [int]$Rounds = 10
)
Set-Location 'C:\Code\korenetnew'
$log = 'C:\Code\korenetnew\_drive_1112.log'
"START $(Get-Date -Format o)" | Set-Content $log
for ($i = 1; $i -le $Rounds; $i++) {
    "==== ROUND $i $(Get-Date -Format o) ====" | Add-Content $log
    & 'C:\Code\korenetnew\_publish_fleet_finalpass.ps1' -Version $Version -Attempts 2 *>> $log
    # check remaining
    try {
        Import-Module Microsoft.Graph.Authentication -ErrorAction SilentlyContinue
        Connect-MgGraph -TenantId 'c44685be-fd01-4433-a3b6-c46d3e11b82c' -Scopes 'AppCatalog.Read.All' -NoWelcome | Out-Null
        $r = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$select=id,displayName&`$expand=appDefinitions(`$select=version)" -OutputType PSObject
        $apps = $r.value; while ($r.'@odata.nextLink') { $r = Invoke-MgGraphRequest -Method GET -Uri $r.'@odata.nextLink' -OutputType PSObject; $apps += $r.value }
        $rem = @($apps | Where-Object { $_.appDefinitions[0].version -eq '111.1.1' }).Count
        "ROUND $i END: @v$Version=$(@($apps | Where-Object { $_.appDefinitions[0].version -eq $Version }).Count) remaining-111.1.1=$rem" | Add-Content $log
        if ($rem -le 1) { "ALL DONE (<=1 remaining)" | Add-Content $log; break }
    } catch { "count-check error: $_" | Add-Content $log }
}
"DONE $(Get-Date -Format o)" | Add-Content $log
