param(
    [switch]$SkipHistory,
    [switch]$SkipSync
)

$ErrorActionPreference = 'Stop'

function Get-SecretValue {
    param(
        [Parameter(Mandatory = $true)]
        [string]$VaultName,

        [Parameter(Mandatory = $true)]
        [string]$SecretName
    )

    az keyvault secret show --vault-name $VaultName --name $SecretName --query value -o tsv
}

function ConvertTo-Base64Url {
    param(
        [Parameter(Mandatory = $true)]
        [byte[]]$Bytes
    )

    [Convert]::ToBase64String($Bytes).TrimEnd('=') -replace '\+', '-' -replace '/', '_'
}

function Get-KeyBytes {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Secret
    )

    if ($Secret.StartsWith('base64:')) {
        return [Convert]::FromBase64String($Secret.Substring(7))
    }

    return [Text.Encoding]::UTF8.GetBytes($Secret)
}

function New-KoreNetJwt {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Secret,

        [Parameter(Mandatory = $true)]
        [string]$Email
    )

    $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
    $exp = [DateTimeOffset]::UtcNow.AddHours(24).ToUnixTimeSeconds()
    $displayName = 'Bryan Maiden'
    $roleSet = 'korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,vault_admin:access,credit_facility:activate,ull:broadcast,settlement:execute,superadmin'

    $headerJson = '{"alg":"HS256","typ":"JWT"}'
    $payloadJson = (@{
        sub = $Email
        email = $Email
        name = $displayName
        role = 'superadmin'
        roles = $roleSet
        iss = 'korenet.cloud'
        aud = 'api.korenet.cloud'
        nbf = $now
        exp = $exp
        iat = $now
    } | ConvertTo-Json -Compress)

    $header = ConvertTo-Base64Url ([Text.Encoding]::UTF8.GetBytes($headerJson))
    $payload = ConvertTo-Base64Url ([Text.Encoding]::UTF8.GetBytes($payloadJson))
    $unsignedToken = "$header.$payload"
    $keyBytes = Get-KeyBytes -Secret $Secret

    $hmac = [System.Security.Cryptography.HMACSHA256]::new($keyBytes)
    try {
        $signatureBytes = $hmac.ComputeHash([Text.Encoding]::UTF8.GetBytes($unsignedToken))
    }
    finally {
        $hmac.Dispose()
    }

    $signature = ConvertTo-Base64Url $signatureBytes
    return "$unsignedToken.$signature"
}

function Write-StepResult {
    param(
        [Parameter(Mandatory = $true)]
        [hashtable]$Payload
    )

    $Payload | ConvertTo-Json -Compress | Write-Output
}

$jwtSecret = Get-SecretValue -VaultName 'koreconfigsa' -SecretName 'JWT-API-KEY'
$elevated = Get-SecretValue -VaultName 'koreconfigsa' -SecretName 'KORENET-ELEVATED-AUTH-TOKEN'
$jwt = New-KoreNetJwt -Secret $jwtSecret -Email 'bryan@korenet.cloud'

$headers = @{
    Authorization = "Bearer $jwt"
    'x-kore-elevated-auth' = $elevated
}

$currentStep = 'list'
$currentVaultId = $null

try {
    $listResponse = Invoke-RestMethod -Uri 'https://api.korenet.cloud/api/Vault/list' -Method Get -Headers $headers
    if ($listResponse.vaults) {
        $vaults = @($listResponse.vaults)
    }
    elseif ($listResponse -is [System.Array]) {
        $vaults = @($listResponse)
    }
    else {
        $vaults = @($listResponse)
    }

    if ($vaults.Count -eq 0) {
        throw 'No vaults returned from list endpoint.'
    }

    $firstVault = $vaults | Select-Object -First 1
    $currentVaultId = $firstVault.vaultId
    Write-StepResult @{
        step = 'list'
        success = $true
        count = $vaults.Count
        exampleVaultId = $firstVault.vaultId
    }

    if (-not $SkipHistory) {
        $currentStep = 'history'
        $historyUri = "https://api.korenet.cloud/api/Posting/history/$($firstVault.vaultId)?limit=5"
        $historyResponse = Invoke-RestMethod -Uri $historyUri -Method Get -Headers $headers
        $historyEntries = if ($historyResponse.entries) { @($historyResponse.entries) } else { @() }

        Write-StepResult @{
            step = 'history'
            success = $true
            vaultId = $firstVault.vaultId
            count = $historyEntries.Count
        }
    }

    if (-not $SkipSync) {
        $currentStep = 'sync'
        $syncBody = @{ global = $true; godmode = $false } | ConvertTo-Json
        $syncResponse = Invoke-RestMethod -Uri 'https://api.korenet.cloud/api/v1/vault/sync' -Method Post -Headers $headers -ContentType 'application/json' -Body $syncBody

        Write-StepResult @{
            step = 'sync'
            success = $syncResponse.success
            status = $syncResponse.data.status
            syncId = $syncResponse.data.syncId
        }
    }
}
catch {
    $exception = $_.Exception
    $message = if ($exception.Response -and $exception.Response.StatusCode) {
        "HTTP $([int]$exception.Response.StatusCode): $($exception.Message)"
    }
    else {
        $exception.Message
    }

    Write-StepResult @{
        step = 'error'
        success = $false
        failedStep = $currentStep
        vaultId = $currentVaultId
        message = $message
    }

    exit 1
}