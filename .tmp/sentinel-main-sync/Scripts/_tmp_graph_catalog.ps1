
Import-Module Microsoft.Graph.Authentication -ErrorAction SilentlyContinue
$next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
$all = @()
while ($next) {
  $page = Invoke-MgGraphRequest -Method GET -Uri $next -ErrorAction Stop
  $all += @($page.value)
  $next = $page.'@odata.nextLink'
}
$all | ConvertTo-Json -Depth 20 -Compress
