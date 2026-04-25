$ErrorActionPreference = 'Stop'

Set-Location "C:\Code\KoreNet\KoreNet"

$vaultName = 'koreconfigsa'
$probePath = Resolve-Path '.\.tmp\dbverify\bin\Debug\net10.0\dbverify.exe'

function Get-SecretValueOrNull {
    param([string]$Name)

    try {
        $value = az keyvault secret show --vault-name $vaultName --name $Name --query value -o tsv --only-show-errors 2>$null
        if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($value)) {
            return $null
        }

        return $value.Trim()
    }
    catch {
        return $null
    }
}

function Invoke-ProbeAttempt {
    param(
        [string]$Source,
        [string]$ConnectionString
    )

    if ([string]::IsNullOrWhiteSpace($ConnectionString)) {
        return [pscustomobject]@{
            source = $Source
            secretExists = $false
            authSucceeded = $false
            exitCode = $null
            stderrContained28P01 = $false
            stderrContainedHostError = $false
            stderrSnippet = $null
        }
    }

    $resultPath = Join-Path $env:TEMP ("dbverify-" + [guid]::NewGuid().ToString() + ".txt")
    $stdoutPath = Join-Path $env:TEMP ("dbverify-" + [guid]::NewGuid().ToString() + ".out")
    $stderrPath = Join-Path $env:TEMP ("dbverify-" + [guid]::NewGuid().ToString() + ".err")

    try {
        $process = Start-Process -FilePath $probePath -ArgumentList @($ConnectionString, $resultPath) -NoNewWindow -Wait -PassThru -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath
        $stderr = if (Test-Path $stderrPath) { Get-Content $stderrPath -Raw } else { '' }
        $authSucceeded = ($process.ExitCode -eq 0) -and (Test-Path $resultPath)

        return [pscustomobject]@{
            source = $Source
            secretExists = $true
            authSucceeded = $authSucceeded
            exitCode = $process.ExitCode
            stderrContained28P01 = [bool]($stderr -match '28P01')
            stderrContainedHostError = [bool]($stderr -match 'No such host is known|Name or service not known|getaddrinfo')
            stderrSnippet = if ([string]::IsNullOrWhiteSpace($stderr)) { $null } else { ($stderr -split "`r?`n" | Select-Object -First 3) -join ' | ' }
            resultFileContent = if ($authSucceeded) { (Get-Content $resultPath -Raw).Trim() } else { $null }
        }
    }
    finally {
        Remove-Item $resultPath, $stdoutPath, $stderrPath -Force -ErrorAction SilentlyContinue
    }
}

$attempts = @()

$pgConnectionString = Get-SecretValueOrNull 'pg-connection-string'
$attempts += Invoke-ProbeAttempt -Source 'pg-connection-string' -ConnectionString $pgConnectionString

$pgAdminPassword = Get-SecretValueOrNull 'pg-admin-password'
$attempts += Invoke-ProbeAttempt -Source 'pg-admin-password:korenet@korenetprog' -ConnectionString $(if ($pgAdminPassword) { "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=korenet_fabric;Username=korenet;Password=$pgAdminPassword;SSL Mode=Require;Trust Server Certificate=true" } else { $null })

$postgresqlPassword = Get-SecretValueOrNull 'postgresql-password'
$attempts += Invoke-ProbeAttempt -Source 'postgresql-password:bryanadmin@korenetprog' -ConnectionString $(if ($postgresqlPassword) { "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=korenet_fabric;Username=bryanadmin;Password=$postgresqlPassword;SSL Mode=Require;Trust Server Certificate=true" } else { $null })

$success = $attempts | Where-Object { $_.authSucceeded } | Select-Object -First 1

$result = [pscustomobject]@{
    attempts = $attempts | ForEach-Object {
        [pscustomobject]@{
            source = $_.source
            secretExists = $_.secretExists
            authSucceeded = $_.authSucceeded
            exitCode = $_.exitCode
            stderrContained28P01 = $_.stderrContained28P01
            stderrContainedHostError = $_.stderrContainedHostError
            stderrSnippet = $_.stderrSnippet
        }
    }
    succeededSource = if ($success) { $success.source } else { $null }
    resultFileContent = if ($success) { $success.resultFileContent } else { $null }
} | ConvertTo-Json -Depth 5 -Compress

$resultPath = Join-Path (Get-Location) '.tmp\test-db-secrets.result.json'
Set-Content -Path $resultPath -Value $result -NoNewline
Write-Output $result