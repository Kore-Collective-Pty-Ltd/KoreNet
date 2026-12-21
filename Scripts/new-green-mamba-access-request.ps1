param(
    [string]$OutputPath = ".\\green-mamba-access-request.generated.json",
    [switch]$OpenFolder
)

$request = [ordered]@{
    requestName = "Green Mamba Production Onboarding"
    generatedAt = (Get-Date).ToString("s") + "Z"
    environment = "production"
    status = "draft"
    primaryUser = [ordered]@{
        displayName = "Green Mamba"
        email = "mamba@korenet.cloud"
    }
    supervisoryTenant = [ordered]@{
        name = "MambaNo5"
        region = "Africa"
    }
    platforms = @(
        [ordered]@{ name = "Stellite Mesh"; requestedAccess = "full_access_requested"; approvedRoleBundle = "" },
        [ordered]@{ name = "Inspector Gadget"; requestedAccess = "full_access_requested"; approvedRoleBundle = "" },
        [ordered]@{ name = "MASS"; requestedAccess = "full_access_requested"; approvedRoleBundle = "" }
    )
    m365 = [ordered]@{
        requested = $true
        upn = "mamba@korenet.cloud"
        licenseSku = ""
    }
    vaultRequest = [ordered]@{
        name = "Green Mamba Nedbank Vault"
        bank = "Nedbank"
        currency = "ZAR"
        requestedValue = 100000000000
        status = "pending_treasury_approval"
    }
    approvals = [ordered]@{
        identityLead = ""
        securityOfficer = ""
        regionalOperationsLead = ""
        complianceOfficer = ""
        treasuryLead = ""
        legalCounsel = ""
    }
}

$json = $request | ConvertTo-Json -Depth 6
$json | Set-Content -Path $OutputPath -Encoding UTF8

Write-Host "Generated request template:" -ForegroundColor Green
Write-Host "  $OutputPath"
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Complete the approval fields in the generated JSON."
Write-Host "2. Attach the form documents from docs/forms/."
Write-Host "3. Submit through the approved identity and treasury workflow."
Write-Host ""
Write-Host "This script does not create users, tenants, credentials, or vaults." -ForegroundColor Yellow
Write-Host "External provisioning commands are intentionally omitted."

if ($OpenFolder) {
    $resolvedPath = Resolve-Path -Path $OutputPath
    Start-Process explorer.exe "/select,$resolvedPath"
}