$ErrorActionPreference = 'Stop'
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
Disconnect-MgGraph -ErrorAction SilentlyContinue | Out-Null
Connect-MgGraph -TenantId 'c44685be-fd01-4433-a3b6-c46d3e11b51f5a0' -Scopes 'Application.ReadWrite.All' -UseDeviceAuthentication -NoWelcome
$ctx = Get-MgContext
if (-not $ctx.Account) { throw 'Graph login did not complete' }
if ($ctx.TenantId -ne 'c44685be-fd01-4433-a3b6-c46d3e11b51f5a0') { throw 'Wrong tenant' }
if (@($ctx.Scopes) -notcontains 'Application.ReadWrite.All') { throw 'Required delegated scope absent' }
$uri = "https://graph.microsoft.com/v1.0/applications?`$filter=appId%20eq%20%27806affba-91cf-427b-b5bd-2442e24b4961%27&`$select=id,appId,web"
$result = Invoke-MgGraphRequest -Method GET -Uri $uri
if (@($result.value).Count -ne 1) { throw 'Expected exactly one app' }
$app = $result.value[0]
$callback = 'https://trading.korenet.cloud/auth/callback'
$before = @($app.web.redirectUris)
$changed = $callback -notin $before
if ($changed) {
    $web = @{}
    foreach ($prop in $app.web.Keys) { $web[$prop] = $app.web[$prop] }
    $web['redirectUris'] = @($before) + $callback
    $body = @{ web = $web } | ConvertTo-Json -Depth 20 -Compress
    Invoke-MgGraphRequest -Method PATCH -Uri ("https://graph.microsoft.com/v1.0/applications/" + $app.id) -Body $body -ContentType 'application/json' | Out-Null
}
$after = (Invoke-MgGraphRequest -Method GET -Uri $uri).value[0]
$afterUris = @($after.web.redirectUris)
if ($callback -notin $afterUris) { throw 'Callback verification failed' }
foreach ($existing in $before) {
    if ($existing -notin $afterUris) { throw "Existing callback removed: $existing" }
}
[pscustomobject]@{
    Account = $ctx.Account
    TenantId = $ctx.TenantId
    ScopePresent = $true
    Changed = $changed
    CallbackPresent = $true
    BeforeCount = $before.Count
    AfterCount = $afterUris.Count
    PreservedExisting = $true
} | ConvertTo-Json -Compress
