#Requires -Version 7
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'

$SHA = '2f108ecd36c6b4d40aeffac239a5c991c36783c7f2eaff3868c9e35d1316099e'
$corr = [guid]::NewGuid().ToString()

$params = [ordered]@{
    slug                  = 'bob-the-builder'
    version               = '90015.0.0'
    externalId            = '8c8a3bd1-bb93-45a6-a495-380783e62b49'
    teamsAppId            = 'd25f6322-3790-4391-9488-02e681d9118a'
    zipSha256             = $SHA
    teamName              = 'KoreNet Docs'
    install               = $true
    execute               = $true
    executionFlag         = $true
    executionIntentObject = [ordered]@{
        runbookId          = 'RB-BOB-M365-HUB-PLUGIN-PUBLISH-001'
        requestedAction    = 'PUBLISH_AND_INSTALL_BOB_M365_HUB_PLUGIN_90015_0_0'
        zipSha256          = $SHA
        movesMoney         = $false
        setsCustomerVisible = $true
    }
}

$env:KORENET_RUNBOOK_ID          = 'RB-BOB-M365-HUB-PLUGIN-PUBLISH-001'
$env:KORENET_CONFIRMATION_PHRASE = 'CONFIRM RUNBOOK EXECUTION: RB-BOB-M365-HUB-PLUGIN-PUBLISH-001'
$env:KORENET_RUNBOOK_PARAMETERS  = ($params | ConvertTo-Json -Depth 6 -Compress)
$env:KORENET_CORRELATION_ID      = $corr
$env:REPO_ROOT                   = 'C:\Code\_fleetgen'

Write-Host "  correlationId : $corr"
Write-Host "  repo root     : $env:REPO_ROOT"
Write-Host ""

C:\Python313\python.exe C:\Code\_fleetgen\Scripts\rb_bob_m365_hub_plugin_publish_001.py
$code = $LASTEXITCODE
Write-Host "`n  exit code: $code"

Remove-Item Env:KORENET_RUNBOOK_ID, Env:KORENET_CONFIRMATION_PHRASE, `
            Env:KORENET_RUNBOOK_PARAMETERS, Env:KORENET_CORRELATION_ID, Env:REPO_ROOT -EA SilentlyContinue
exit $code
