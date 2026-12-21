param(
    [string]$GatewayBaseUrl = "http://eternal-gateway.kore-gateway.svc.cluster.local",
    [string[]]$Scopes = @("SETTLEMENT", "IDENTITY", "MESSAGING", "RESERVE_SYNC"),
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-ConstitutionHash([string]$sovereignId) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes("korenet-constitution-v1:$sovereignId")
    return [BitConverter]::ToString([System.Security.Cryptography.SHA256]::Create().ComputeHash($bytes)).Replace("-", "").ToLowerInvariant()
}

$participants = @(
    @{ SovereignId = "sovereign/korenet"; LegalName = "KoreNet"; Jurisdiction = "ZA" },
    @{ SovereignId = "sovereign/kore-collective"; LegalName = "Kore Collective"; Jurisdiction = "ZA" },
    @{ SovereignId = "sovereign/korechain"; LegalName = "KoreChain"; Jurisdiction = "ZA" },
    @{ SovereignId = "sovereign/korenation"; LegalName = "KoreNation"; Jurisdiction = "ZA" },
    @{ SovereignId = "sovereign/bryan-wayne-maiden"; LegalName = "Bryan Wayne Maiden"; Jurisdiction = "US" },
    @{ SovereignId = "sovereign/media-law-group"; LegalName = "Media Law Group"; Jurisdiction = "US" },
    @{ SovereignId = "sovereign/lara-lavi"; LegalName = "Lara Lavi"; Jurisdiction = "US" },
    @{ SovereignId = "sovereign/e-pappas"; LegalName = "E PaPPAS"; Jurisdiction = "US" },
    @{ SovereignId = "sovereign/groth-law-firm"; LegalName = "Groth Law Firm"; Jurisdiction = "US" }
)

$scopeCsv = $Scopes -join ","
$script:RegisteredPairs = @{}

function Register-BilateralTreaty($PartyA, $PartyB) {
    if ($PartyA.SovereignId -eq $PartyB.SovereignId) { return }
    $pairKey = (@($PartyA.SovereignId, $PartyB.SovereignId) | Sort-Object) -join "|"
    if ($script:RegisteredPairs.ContainsKey($pairKey)) { return }
    $script:RegisteredPairs[$pairKey] = $true
    $body = @{
        treatyName = "Bilateral Fleet Treaty - $($PartyA.LegalName) / $($PartyB.LegalName)"
        participantASovereignId = $PartyA.SovereignId
        participantAJurisdiction = $PartyA.Jurisdiction
        participantAConstitutionHash = (Get-ConstitutionHash $PartyA.SovereignId)
        participantBSovereignId = $PartyB.SovereignId
        participantBJurisdiction = $PartyB.Jurisdiction
        participantBConstitutionHash = (Get-ConstitutionHash $PartyB.SovereignId)
        permittedScopes = $scopeCsv
        withdrawalNoticeDays = 90
    } | ConvertTo-Json -Depth 5
    $uri = "$($GatewayBaseUrl.TrimEnd('/'))/api/v1/treaties/register"
    $headers = @{
        "X-Sovereign-Id" = $PartyA.SovereignId
        "X-Target-Sovereign-Id" = $PartyB.SovereignId
        "X-Sovereign-Scope" = "SETTLEMENT"
        "Content-Type" = "application/json"
    }
    if ($DryRun) { Write-Host "[dry-run] $($PartyA.SovereignId) <-> $($PartyB.SovereignId)"; return }
    try {
        $r = Invoke-RestMethod -Method Post -Uri $uri -Headers $headers -Body $body
        Write-Host "OK  $($PartyA.SovereignId) <-> $($PartyB.SovereignId) treaty=$($r.treatyId)" -ForegroundColor Green
    } catch {
        Write-Host "FAIL $($PartyA.SovereignId) <-> $($PartyB.SovereignId): $($_.Exception.Message)" -ForegroundColor Red
        throw
    }
}

for ($i = 0; $i -lt $participants.Count; $i++) {
    for ($j = $i + 1; $j -lt $participants.Count; $j++) {
        Register-BilateralTreaty $participants[$i] $participants[$j]
    }
}
Write-Host "Done fleet mesh ($($script:RegisteredPairs.Count) pairs)." -ForegroundColor Green
