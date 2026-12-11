$APP='40509499-c09d-481f-ba4b-8e514efcad0f'; $TEN='c44685be-fd01-4433-a3b6-c46d3e11b82c'; $DN='devin-defs-temp'
$cred = az ad app credential reset --id $APP --append --display-name $DN -o json | ConvertFrom-Json
$tok=$null
for($i=1;$i -le 6 -and -not $tok;$i++){ try { $r=Invoke-RestMethod -Method POST -Uri "https://login.microsoftonline.com/$TEN/oauth2/v2.0/token" -Body @{grant_type='client_credentials';client_id=$APP;client_secret=$cred.password;scope='https://graph.microsoft.com/.default'} -ContentType 'application/x-www-form-urlencoded'; $tok=$r.access_token } catch { Start-Sleep 15 } }
$H=@{Authorization="Bearer $tok"}
$apps = Invoke-RestMethod -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps" -Headers $H
$ga = $apps.value | Where-Object {$_.externalId -eq 'ec240c51-f030-4c33-8691-55d7a9dffb0b'}
foreach($a in $ga){
  $full = Invoke-RestMethod -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($a.id)?`$expand=appDefinitions" -Headers $H
  Write-Host "teamsApp $($a.id): $($a.displayName)"
  $full.appDefinitions | ForEach-Object { Write-Host "  v$($_.version) $($_.publishingState)" }
}
$kids=(az ad app credential list --id $APP -o json|ConvertFrom-Json)|?{$_.displayName -eq $DN}; foreach($k in $kids){ az ad app credential delete --id $APP --key-id $k.keyId | Out-Null }
