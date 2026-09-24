#requires -Version 7
[CmdletBinding()]
param(
    [switch] $NamespaceOnly,
    [switch] $CorrectedCandidate
)

$ErrorActionPreference = 'Stop'
$image = 'korenetsacr.azurecr.io/korenet/approval-restore-api@sha256:f5f806d344517f114c62eb9617dac0fcf99fec326e8f688e1c78ed0776131312'
$buildCorrelation = 'f11ebee4-f6b0-4c2a-9854-90298024f6b9'
if ($CorrectedCandidate) {
    $image = 'korenetsacr.azurecr.io/korenet/approval-restore-api@sha256:2f2d4327ead7bd7bffd313ae5cb1ae07fc203d4b62bcd941a4c0e0c9a64ee435'
    $buildCorrelation = 'faee52a1-d31d-4309-8513-cb147826e319'
}
$name = 'approval-restore-refusal-' + [guid]::NewGuid().ToString('N')
$created = $false
$result = $null
try {
    $imageJson = docker image inspect $image
    if ($LASTEXITCODE) { throw 'Verified candidate image is not available locally.' }
    $metadata = ($imageJson -join "`n" | ConvertFrom-Json)[0]
    if ($metadata.RepoDigests -notcontains $image) { throw 'Candidate digest mismatch.' }
    if ($metadata.Config.User -ne '10001') { throw 'Unexpected candidate runtime user.' }
    if (($metadata.Config.Entrypoint -join ' ') -ne 'dotnet KoreNet.API.dll') {
        throw 'Unexpected candidate entrypoint.'
    }
    $configurationArgs = @()
    if ($NamespaceOnly) {
        $configurationArgs = @('--env', 'ServiceBus__NamespaceFqdn=approval-refusal-test.servicebus.windows.net')
    }
    docker create --name $name --pull never --network none --read-only --user 10001 `
        --cap-drop ALL --security-opt no-new-privileges --memory 1g --cpus 1 `
        --pids-limit 128 --ulimit core=0 --no-healthcheck --log-driver local `
        --log-opt max-size=1m --log-opt max-file=1 --log-opt compress=false `
        --tmpfs /tmp:rw,noexec,nosuid,size=64m --env ASPNETCORE_ENVIRONMENT=Production `
        @configurationArgs $image | Out-Null
    if ($LASTEXITCODE) { throw 'Could not create isolated test container.' }
    $created = $true
    $container = ((docker inspect $name) -join "`n" | ConvertFrom-Json)[0]
    if ($LASTEXITCODE) { throw 'Could not inspect test isolation.' }
    if ($container.HostConfig.NetworkMode -ne 'none' -or
        -not $container.HostConfig.ReadonlyRootfs -or
        $container.HostConfig.Privileged -or
        @($container.HostConfig.Binds).Where({ $null -ne $_ }).Count -or
        @($container.Mounts).Where({ $_.Type -ne 'tmpfs' }).Count -or
        @($container.HostConfig.PortBindings.PSObject.Properties).Count) {
        throw 'Container isolation does not match the rehearsal contract.'
    }
    docker start $name | Out-Null
    if ($LASTEXITCODE) { throw 'Could not start isolated test container.' }
    $startInfo = [Diagnostics.ProcessStartInfo]::new('docker')
    $startInfo.ArgumentList.Add('wait')
    $startInfo.ArgumentList.Add($name)
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.UseShellExecute = $false
    $waiter = [Diagnostics.Process]::Start($startInfo)
    try {
        if (-not $waiter.WaitForExit(60000)) {
            $waiter.Kill($true)
            throw 'INCONCLUSIVE: candidate did not exit within the 60-second bound.'
        }
        if ($waiter.ExitCode) { throw 'Container wait failed.' }
    } finally {
        $waiter.Dispose()
    }
    $state = ((docker inspect $name) -join "`n" | ConvertFrom-Json)[0].State
    if ($LASTEXITCODE) { throw 'Could not read candidate termination state.' }
    $logs = (docker logs $name 2>&1 | Out-String)
    if ($LASTEXITCODE) { throw 'Could not read candidate startup evidence.' }
    $configurationRefusal = $logs -match 'PRODUCTION-ENFORCEMENT|VECTOR_ZULU_JWT_SECRET_MISSING|Azure Service Bus authentication is required|Microsoft Graph.*required'
    $exceptionTypes = @([regex]::Matches($logs, '\bSystem\.[A-Za-z.]+Exception\b') |
        ForEach-Object { $_.Value } | Sort-Object -Unique)
    $startupBlocker = if ($logs -match 'Service Bus connection string is required|Azure Service Bus authentication is required') {
        'SERVICEBUS_CONFIGURATION_REQUIRED'
    } elseif ($logs -match 'VECTOR_ZULU_JWT_SECRET_MISSING') {
        'VECTOR_ZULU_CONFIGURATION_REQUIRED'
    } elseif ($logs -match 'Microsoft Graph.*required') {
        'GRAPH_CONFIGURATION_REQUIRED'
    } else {
        'UNCLASSIFIED'
    }
    $listenerObserved = $logs -match 'Now listening on:'
    $expectedBlocker = if ($CorrectedCandidate -and $NamespaceOnly) {
        'GRAPH_CONFIGURATION_REQUIRED'
    } else {
        'SERVICEBUS_CONFIGURATION_REQUIRED'
    }
    $passed = $state.ExitCode -ne 0 -and -not $state.OOMKilled -and
        $configurationRefusal -and -not $listenerObserved -and
        $startupBlocker -eq $expectedBlocker
    $result = [ordered]@{
        eventType = 'approval.restore.isolated.refusal.test'
        timestampUtc = [DateTimeOffset]::UtcNow.ToString('o')
        image = $image
        correlationId = '07d89486-d6e7-49f9-8900-a566cfcb16bd'
        causationId = $buildCorrelation
        status = $(if ($passed) { 'PASS' } else { 'INCONCLUSIVE' })
        exitCode = $state.ExitCode
        oomKilled = $state.OOMKilled
        configurationRefusalObserved = $configurationRefusal
        startupBlocker = $startupBlocker
        expectedStartupBlocker = $expectedBlocker
        expectedBlockerObserved = $startupBlocker -eq $expectedBlocker
        exceptionTypes = $exceptionTypes
        cleanShutdownEstablished = $false
        namespaceOnlyTest = [bool]$NamespaceOnly
        correctedCandidate = [bool]$CorrectedCandidate
        listenerObserved = $listenerObserved
        network = 'none'
        readOnlyRoot = $true
        hostMounts = $false
        publishedPorts = $false
        productionCredentialsInjected = $false
        deploymentPerformed = $false
        provesRuntimeReadiness = $false
    }
} finally {
    if ($created) {
        docker rm --force $name | Out-Null
        if ($LASTEXITCODE) { throw "Test container cleanup failed: $name" }
    }
}
$result | ConvertTo-Json -Depth 4
if ($result.status -ne 'PASS') { throw 'Candidate refusal behavior was not established.' }