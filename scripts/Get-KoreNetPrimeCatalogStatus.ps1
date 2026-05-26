#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
if (-not (Get-MgContext)) {
    Connect-MgGraph -Scopes AppCatalog.ReadWrite.All,Policy.Read.All -UseDeviceAuthentication -NoWelcome
}

$externalId = 'e3a7f2c1-9b4d-4e8f-b5c0-6d1a8e2f9c3b'
$next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$expand=appDefinitions'
$all = @()
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    $all += @($page.value)
    $next = $page.'@odata.nextLink'
}

$matches = @($all | Where-Object {
    $_.externalId -eq $externalId -or
    $_.displayName -match 'KoreNet Prime|Copilot Prime'
})

$result = [ordered]@{
    matchCount = $matches.Count
    apps       = @($matches | ForEach-Object {
        $pub = @($_.appDefinitions | Where-Object { $_.publishingState -eq 'published' })
        [ordered]@{
            id           = $_.id
            externalId   = $_.externalId
            displayName  = $_.displayName
            distribution = $_.distributionMethod
            publishedVersions = @($pub | ForEach-Object { $_.version })
            publishingStates  = @($pub | ForEach-Object { $_.publishingState })
        }
    })
}

# Teams app permission policies (if accessible)
try {
    $policies = Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/beta/teamwork/teamsAppSettings'
    $result.teamsAppSettings = $policies
} catch {
    $result.teamsAppSettingsError = $_.Exception.Message
}

$result | ConvertTo-Json -Depth 8
