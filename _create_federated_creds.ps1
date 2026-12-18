#Requires -Version 5.1
# Creates federated credentials linking AKS service accounts to managed identities.

$OIDC_ISSUER = "https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/"
$RG = "korenetprod"
$NAMESPACE = "korenet-copilot"
$AUDIENCE = "api://AzureADTokenExchange"

$fedCreds = @(
    @{ IdentityName = "uami-mcp-eventbus-korenet-prod"; ServiceAccount = "mcp-eventbus-sa";  FedCredName = "mcp-eventbus-aks-fedcred" },
    @{ IdentityName = "uami-mcp-korenet-korenet-prod";  ServiceAccount = "mcp-korenet-sa";   FedCredName = "mcp-korenet-aks-fedcred"  },
    @{ IdentityName = "uami-mcp-graph-korenet-prod";    ServiceAccount = "mcp-graph-sa";     FedCredName = "mcp-graph-aks-fedcred"    }
)

foreach ($fc in $fedCreds) {
    Write-Host "Creating federated credential: $($fc.FedCredName) ..." -ForegroundColor Cyan

    az.cmd identity federated-credential create `
        --name $fc.FedCredName `
        --identity-name $fc.IdentityName `
        --resource-group $RG `
        --issuer $OIDC_ISSUER `
        --subject "system:serviceaccount:${NAMESPACE}:$($fc.ServiceAccount)" `
        --audiences $AUDIENCE `
        -o json

    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  Failed to create $($fc.FedCredName) (may already exist - checking...)"
        az.cmd identity federated-credential show --name $fc.FedCredName --identity-name $fc.IdentityName --resource-group $RG -o table 2>&1
    } else {
        Write-Host "  OK" -ForegroundColor Green
    }
}

Write-Host "`nAll federated credentials processed." -ForegroundColor Green
