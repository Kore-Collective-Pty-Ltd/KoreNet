Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
Connect-MgGraph -Scopes 'AppCatalog.Read.All' -NoWelcome -ErrorAction Stop | Out-Null
$new = @(
  @{ slug='admiral-togo';           id='53e14a7e-dd7b-4afc-aaa1-6a5d8252e0b7' },
  @{ slug='autonomous-operator';    id='aab4373f-c7c7-402b-8f22-a04af20dcc88' },
  @{ slug='invisible-hand';         id='722ef02a-dad0-414f-aa02-227a8a7a4dcc' },
  @{ slug='the-scribe';             id='5b4dfefe-9ebf-47f6-9589-ea486b104db5' },
  @{ slug='eternal-dragon-kingdom'; id='6815cbec-8c8e-42b3-b1fd-0c1f0cc15f6a' }
)
Write-Host '=== newly published this session ==='
foreach ($n in $new) {
  try {
    $r = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($n.id)?`$expand=appDefinitions"
    $d = @($r.appDefinitions)[0]
    Write-Host ("  OK  {0,-24} dist={1} ver={2} state={3}" -f $n.slug, $r.distributionMethod, $d.version, $d.publishingState)
  } catch {
    Write-Host ("  MISS {0,-24} {1}" -f $n.slug, ($_.Exception.Message))
  }
}
# total org-distributed catalog apps
$org = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$select=id"
Write-Host ("`n  total org-distributed catalog apps = {0}" -f (@($org.value).Count))
