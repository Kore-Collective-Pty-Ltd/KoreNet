<#
.SYNOPSIS
    Owner-run ACR image build bound to the current git commit, with UTF-8 safe
    Azure CLI invocation and an immutable digest receipt.

.DESCRIPTION
    Builds one image in Azure Container Registry with `az acr build` and reports
    the resulting digest. It exists because streaming `az acr build` logs on a
    Windows console crashes the local CLI with
    `UnicodeEncodeError: 'charmap' codec can't encode characters` (colorama
    writing pip's non-ASCII progress output through cp1252) even though the
    remote build keeps running, and because `:latest` tags are mutable.

    How this script avoids that failure:
      * The build is queued with `--no-logs --no-wait`; the script then polls
        `az acr task show-run` (falling back to `az acr task list-runs`) so no
        build output is ever streamed through the console encoder.
      * PYTHONIOENCODING=utf-8, PYTHONUTF8=1 and a BOM-less UTF-8
        [Console]::OutputEncoding are set for this process. The Windows MSI
        launcher (wbin\az.cmd) starts Python with `-I`, which ignores PYTHON*
        environment variables, so for that layout the bundled python.exe is
        invoked directly as `python.exe -I -X utf8 -B -m azure.cli`, which keeps
        the launcher's isolation flags and forces UTF-8 mode. Other installs are
        invoked through `az` with the environment variables above.
      * AZURE_CORE_NO_COLOR=true keeps colorama out of the output path.

    Tagging rules (fail closed):
      * The tag is always `<Service>:<12-char git short SHA>` of the repository
        that contains -Context. There is no free-form tag parameter.
      * -ExtraTag is optional, must contain that short SHA, and may never be a
        mutable name such as latest, stable, main, prod or staging.
      * The build is refused when the context or Dockerfile has uncommitted,
        untracked or git-ignored files (az uploads all of them except
        .dockerignore matches), because the uploaded context would not match
        the SHA. -AllowDirtySource overrides this and tags
        `<sha>-dirty-<UTC timestamp>`.
      * If the SHA tag already exists in the registry the script does not
        rebuild (that would move the tag); it reports the existing digest.

    The script never logs in, never reads secrets, never deploys and never
    changes a cluster. Sign in first yourself (`az login`, interactive or
    device code) with an identity that may run ACR tasks.

    Output: progress goes to the host; the last line on stdout is one JSON
    object with correlationId, service, tag, digest, runId and status.
    Exit codes: 0 = Succeeded or AlreadyExists, 1 = build failed / timed out /
    digest unverifiable, 2 = invalid input or precondition failure.

.PARAMETER Service
    ACR repository name, e.g. ledger-dashboard. Must not include a tag or digest.

.PARAMETER Dockerfile
    Path to the Dockerfile. Passed to az as an absolute path because
    `az acr build --file` resolves relative paths against the working directory,
    not against the build context.

.PARAMETER Context
    Build context directory, e.g. services/ledger-dashboard.

.PARAMETER Registry
    ACR name (not login server). Default korenetsacr.

.PARAMETER ExtraTag
    Optional additional immutable tag; must contain the git short SHA.

.PARAMETER TimeoutMinutes
    Server-side build timeout and local polling budget (5-480). Default 60.

.PARAMETER PollSeconds
    Seconds between status polls (5-300). Default 15.

.PARAMETER ShowLogs
    After the run finishes, fetch its log with `az acr task logs --run-id`
    (UTF-8 safe) and print it.

.PARAMETER LogPath
    With -ShowLogs, also write the run log to this file (UTF-8, no BOM).

.PARAMETER AllowDirtySource
    Build from a context with local changes; the tag becomes
    `<sha>-dirty-<yyyyMMddHHmmss>` and the receipt records sourceDirty=true.

.PARAMETER CorrelationId
    Optional UUID for the receipt; a new one is generated when omitted.

.EXAMPLE
    # Ledger dashboard, from the repository root:
    .\Scripts\build\Invoke-AcrImageBuild.ps1 -Service ledger-dashboard `
        -Dockerfile services/ledger-dashboard/Dockerfile `
        -Context services/ledger-dashboard

.EXAMPLE
    # Several services, capturing each JSON receipt line:
    foreach ($svc in 'ledger-dashboard', 'swift-dashboard') {
        $receipt = .\Scripts\build\Invoke-AcrImageBuild.ps1 -Service $svc `
            -Dockerfile "services/$svc/Dockerfile" -Context "services/$svc" |
            Select-Object -Last 1 | ConvertFrom-Json
        "$($receipt.service) $($receipt.status) $($receipt.digest)"
    }

.EXAMPLE
    # Fetch the run log afterwards and keep a copy:
    .\Scripts\build\Invoke-AcrImageBuild.ps1 -Service ledger-dashboard `
        -Dockerfile services/ledger-dashboard/Dockerfile `
        -Context services/ledger-dashboard -ShowLogs -LogPath .\ledger-dashboard-build.log
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-z0-9]+(?:[._-][a-z0-9]+)*(?:/[a-z0-9]+(?:[._-][a-z0-9]+)*)*$')]
    [string]$Service,

    [Parameter(Mandatory = $true)]
    [string]$Dockerfile,

    [Parameter(Mandatory = $true)]
    [string]$Context,

    [ValidatePattern('^[a-zA-Z0-9]{5,50}$')]
    [string]$Registry = 'korenetsacr',

    [string]$ExtraTag,

    [ValidateRange(5, 480)]
    [int]$TimeoutMinutes = 60,

    [ValidateRange(5, 300)]
    [int]$PollSeconds = 15,

    [switch]$ShowLogs,

    [string]$LogPath,

    [switch]$AllowDirtySource,

    [ValidatePattern('^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$')]
    [string]$CorrelationId = ([guid]::NewGuid().ToString())
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# --- UTF-8 everywhere ---------------------------------------------------------
$utf8NoBom = [Text.UTF8Encoding]::new($false)
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
$env:AZURE_CORE_NO_COLOR = 'true'
# `az acr build --no-wait` prints nothing on stdout; the run id is only in the
# "Queued a build with ID" warning, so warnings must not be suppressed.
$env:AZURE_CORE_ONLY_SHOW_ERRORS = 'false'
try {
    [Console]::OutputEncoding = $utf8NoBom
    [Console]::InputEncoding = $utf8NoBom
} catch {
    # No attached console (e.g. some CI hosts); native output decoding still
    # follows $OutputEncoding below.
    Write-Verbose "Console encoding not settable: $($_.Exception.Message)"
}
$OutputEncoding = $utf8NoBom

$terminalStatuses = @('Succeeded', 'Failed', 'Canceled', 'Error', 'Timeout')
$mutableTagNames = @(
    'latest', 'stable', 'main', 'master', 'dev', 'develop', 'development',
    'prod', 'production', 'staging', 'stage', 'test', 'qa', 'uat', 'current',
    'edge', 'nightly', 'release', 'canary', 'preview', 'live', 'head'
)
$tagPattern = '^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$'
$digestPattern = '^sha256:[a-f0-9]{64}$'

$receipt = [ordered]@{
    eventType           = 'acr.image.build'
    correlationId       = $CorrelationId
    timestampUtc        = $null
    registry            = $Registry
    service             = $Service
    tag                 = $null
    extraTag            = $null
    image               = $null
    digest              = $null
    runId               = $null
    status              = 'NotStarted'
    sourceSha           = $null
    sourceDirty         = $false
    deploymentPerformed = $false
    error               = $null
}

function Write-Step {
    param([string]$Message, [string]$Color = 'Cyan')
    Write-Host "[$CorrelationId] $Message" -ForegroundColor $Color
}

function Complete-Run {
    param([int]$ExitCode, [string]$Status, [string]$ErrorMessage)
    if ($Status) { $receipt.status = $Status }
    if ($ErrorMessage) {
        $receipt.error = $ErrorMessage
        Write-Step $ErrorMessage 'Red'
    }
    $receipt.timestampUtc = [DateTime]::UtcNow.ToString('o')
    Write-Output ($receipt | ConvertTo-Json -Compress -Depth 4)
    exit $ExitCode
}

# --- Azure CLI resolution -----------------------------------------------------
$azCommand = Get-Command az -CommandType Application, ExternalScript -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $azCommand) {
    Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage 'Azure CLI (az) is not on PATH.'
}
$azExe = $azCommand.Source
$azPrefix = @()
$isWindowsHost = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
if ($isWindowsHost -and $azExe -match '[\\/]wbin[\\/]az\.cmd$') {
    $bundledPython = Join-Path (Split-Path (Split-Path $azExe -Parent) -Parent) 'python.exe'
    if (Test-Path -LiteralPath $bundledPython -PathType Leaf) {
        # Same flags as az.cmd (-I isolated, -B no .pyc) plus -X utf8, which an
        # isolated interpreter honours where PYTHONUTF8 would be ignored.
        $azExe = $bundledPython
        $azPrefix = @('-I', '-X', 'utf8', '-B', '-m', 'azure.cli')
        $env:AZ_INSTALLER = 'MSI'
    }
}

function Invoke-Az {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $stdout = [Collections.Generic.List[string]]::new()
    $stderr = [Collections.Generic.List[string]]::new()
    try {
        & $azExe @azPrefix @Arguments 2>&1 | ForEach-Object {
            if ($_ -is [Management.Automation.ErrorRecord]) {
                $stderr.Add($_.ToString())
            } else {
                $stdout.Add([string]$_)
            }
        }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    [pscustomobject]@{
        ExitCode = $code
        StdOut   = ($stdout -join "`n").Trim()
        StdErr   = ($stderr -join "`n").Trim()
    }
}

function Get-TagDigest {
    param([string]$Tag)
    $result = Invoke-Az @('acr', 'repository', 'show', '--name', $Registry,
        '--image', "${Service}:${Tag}", '--query', 'digest', '--output', 'tsv')
    if ($result.ExitCode -eq 0 -and $result.StdOut) {
        return [pscustomobject]@{ Exists = $true; Digest = $result.StdOut; Error = $null }
    }
    if ($result.StdErr -match '(?i)not\s*found|MANIFEST_UNKNOWN|NAME_UNKNOWN|does not exist') {
        return [pscustomobject]@{ Exists = $false; Digest = $null; Error = $null }
    }
    return [pscustomobject]@{ Exists = $null; Digest = $null; Error = $result.StdErr }
}

function Get-RunStatus {
    param([string]$RunId)
    $show = Invoke-Az @('acr', 'task', 'show-run', '--registry', $Registry,
        '--run-id', $RunId, '--query', 'status', '--output', 'tsv')
    if ($show.ExitCode -eq 0 -and $show.StdOut) { return $show.StdOut }
    $list = Invoke-Az @('acr', 'task', 'list-runs', '--registry', $Registry, '--top', '25',
        '--query', "[?runId=='$RunId'].status | [0]", '--output', 'tsv')
    if ($list.ExitCode -eq 0 -and $list.StdOut) { return $list.StdOut }
    Write-Step ("Status poll failed: $($show.StdErr) $($list.StdErr)".Trim()) 'Yellow'
    return $null
}

# --- Inputs and source binding ------------------------------------------------
$contextItem = Get-Item -LiteralPath $Context -ErrorAction SilentlyContinue
if (-not $contextItem -or -not $contextItem.PSIsContainer) {
    Complete-Run -ExitCode 2 -Status 'InvalidInput' -ErrorMessage "Context is not a directory: $Context"
}
$dockerfileItem = Get-Item -LiteralPath $Dockerfile -ErrorAction SilentlyContinue
if (-not $dockerfileItem -or $dockerfileItem.PSIsContainer) {
    Complete-Run -ExitCode 2 -Status 'InvalidInput' -ErrorMessage "Dockerfile is not a file: $Dockerfile"
}
$contextPath = $contextItem.FullName
$dockerfilePath = $dockerfileItem.FullName
if ($LogPath -and -not $ShowLogs) {
    Complete-Run -ExitCode 2 -Status 'InvalidInput' -ErrorMessage '-LogPath requires -ShowLogs.'
}

$repoRoot = (& git -C $contextPath rev-parse --show-toplevel 2>$null)
if ($LASTEXITCODE -ne 0 -or -not $repoRoot) {
    Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage "Context is not inside a git repository: $contextPath"
}
$sourceSha = (& git -C $repoRoot rev-parse HEAD 2>$null)
$shortSha = (& git -C $repoRoot rev-parse --short=12 HEAD 2>$null)
if ($sourceSha -notmatch '^[0-9a-f]{40}$' -or $shortSha -notmatch '^[0-9a-f]{12}$') {
    Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage 'Unable to resolve git HEAD commit.'
}
$receipt.sourceSha = $sourceSha

# az acr build uploads everything in the context except .dockerignore matches,
# including git-ignored files, so ignored files count as drift from the SHA.
$dirty = @(& git -C $repoRoot status --porcelain --untracked-files=all --ignored=matching -- $contextPath $dockerfilePath 2>$null)
if ($LASTEXITCODE -ne 0) {
    Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage 'git status failed for the build context.'
}
$tag = $shortSha
if ($dirty.Count -gt 0) {
    if (-not $AllowDirtySource) {
        $sample = ($dirty | Select-Object -First 5) -join '; '
        Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage ("Build context has $($dirty.Count) uncommitted, untracked or " +
            "ignored path(s) (e.g. $sample); commit or remove them so the image is bound to a SHA, or pass -AllowDirtySource.")
    }
    $tag = "$shortSha-dirty-$([DateTime]::UtcNow.ToString('yyyyMMddHHmmss'))"
    $receipt.sourceDirty = $true
    Write-Step "Building from a dirty context; tag $tag is not reproducible from $sourceSha." 'Yellow'
}

$requestedTags = @(@($tag, $ExtraTag) | Where-Object { $_ })
foreach ($candidate in $requestedTags) {
    if ($candidate -notmatch $tagPattern) {
        Complete-Run -ExitCode 2 -Status 'InvalidInput' -ErrorMessage "Invalid tag '$candidate'."
    }
    if ($mutableTagNames -contains $candidate.ToLowerInvariant()) {
        Complete-Run -ExitCode 2 -Status 'InvalidInput' -ErrorMessage "Refusing mutable tag '$candidate'; tags must be bound to a commit SHA."
    }
}
if ($ExtraTag -and $ExtraTag -notlike "*$shortSha*") {
    Complete-Run -ExitCode 2 -Status 'InvalidInput' -ErrorMessage "-ExtraTag '$ExtraTag' must contain the commit short SHA '$shortSha'."
}
if ($ExtraTag -eq $tag) { $ExtraTag = $null }
$receipt.tag = $tag
if ($ExtraTag) { $receipt.extraTag = $ExtraTag }
$requestedTags = @(@($tag, $ExtraTag) | Where-Object { $_ })

# --- Registry preconditions (read-only) ---------------------------------------
$account = Invoke-Az @('account', 'show', '--query', 'id', '--output', 'tsv')
if ($account.ExitCode -ne 0 -or -not $account.StdOut) {
    Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage 'Not signed in to Azure CLI. Run `az login` yourself, then retry.'
}
$loginServerResult = Invoke-Az @('acr', 'show', '--name', $Registry, '--query', 'loginServer', '--output', 'tsv')
if ($loginServerResult.ExitCode -ne 0 -or -not $loginServerResult.StdOut) {
    Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage "Cannot read registry '$Registry': $($loginServerResult.StdErr)"
}
$loginServer = $loginServerResult.StdOut

foreach ($candidate in $requestedTags) {
    $existing = Get-TagDigest -Tag $candidate
    if ($null -eq $existing.Exists) {
        Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage "Cannot determine whether ${Service}:$candidate exists: $($existing.Error)"
    }
    if ($existing.Exists) {
        if ($candidate -ne $tag) {
            Complete-Run -ExitCode 2 -Status 'PreconditionFailed' -ErrorMessage "Extra tag ${Service}:$candidate already exists; refusing to move it."
        }
        if ($existing.Digest -notmatch $digestPattern) {
            Complete-Run -ExitCode 1 -Status 'DigestUnverified' -ErrorMessage "Existing ${Service}:$candidate has unexpected digest '$($existing.Digest)'."
        }
        $receipt.digest = $existing.Digest
        $receipt.image = "$loginServer/$Service@$($existing.Digest)"
        Write-Step "${Service}:$candidate already exists at $($existing.Digest); not rebuilding (tags are immutable)." 'Green'
        Complete-Run -ExitCode 0 -Status 'AlreadyExists'
    }
}

# --- Queue the build without streaming logs -----------------------------------
$buildArgs = @('acr', 'build', '--registry', $Registry, '--image', "${Service}:$tag")
if ($ExtraTag) { $buildArgs += @('--image', "${Service}:$ExtraTag") }
$buildArgs += @('--file', $dockerfilePath, '--timeout', [string]($TimeoutMinutes * 60),
    '--no-logs', '--no-wait', '--output', 'json', $contextPath)

Write-Step "Uploading $contextPath and queuing $loginServer/${Service}:$tag (source $sourceSha)..."
$queued = Invoke-Az $buildArgs
if ($queued.StdErr) { Write-Host $queued.StdErr }
if ($queued.ExitCode -ne 0) {
    Complete-Run -ExitCode 1 -Status 'QueueFailed' -ErrorMessage "az acr build failed to queue (exit $($queued.ExitCode))."
}
# With --no-wait the CLI core discards the command result, so stdout is empty
# and the run id is only in the stderr warning. Fall back to the run list
# filtered by the exact image tag if that warning is missing.
$runId = $null
if ($queued.StdErr -match 'Queued a build with ID:\s*([A-Za-z0-9]+)') {
    $runId = $Matches[1]
}
if (-not $runId) {
    $byImage = Invoke-Az @('acr', 'task', 'list-runs', '--registry', $Registry, '--image', "${Service}:$tag",
        '--top', '1', '--query', '[0].runId', '--output', 'tsv')
    if ($byImage.ExitCode -eq 0 -and $byImage.StdOut -match '^[A-Za-z0-9]+$') { $runId = $byImage.StdOut }
}
if (-not $runId) {
    Complete-Run -ExitCode 1 -Status 'QueueFailed' -ErrorMessage ("az acr build exited 0 but no run id could be resolved; a run may still have " +
        "been queued. Check: az acr task list-runs --registry $Registry --image ${Service}:$tag")
}
$receipt.runId = $runId
$receipt.status = 'Queued'
Write-Step "Queued run $runId; polling every $PollSeconds s."

# --- Poll to a terminal state -------------------------------------------------
$deadline = [DateTime]::UtcNow.AddMinutes($TimeoutMinutes + 10)
$status = $null
$lastStatus = $null
$consecutiveFailures = 0
while ([DateTime]::UtcNow -lt $deadline) {
    $status = Get-RunStatus -RunId $runId
    if ($status) {
        $consecutiveFailures = 0
        if ($status -ne $lastStatus) {
            Write-Step "Run $runId status: $status"
            $lastStatus = $status
        }
        if ($terminalStatuses -contains $status) { break }
    } else {
        $consecutiveFailures++
        if ($consecutiveFailures -ge 5) {
            Complete-Run -ExitCode 1 -Status 'Unknown' -ErrorMessage "Lost track of run $runId after 5 failed status polls."
        }
    }
    Start-Sleep -Seconds $PollSeconds
}
if ($terminalStatuses -notcontains $status) {
    Complete-Run -ExitCode 1 -Status 'PollTimeout' -ErrorMessage "Run $runId did not finish within the polling budget (last status: $status)."
}
$receipt.status = $status

# --- Optional UTF-8 safe log retrieval ----------------------------------------
if ($ShowLogs) {
    $logs = Invoke-Az @('acr', 'task', 'logs', '--registry', $Registry, '--run-id', $runId, '--no-format')
    if ($logs.ExitCode -eq 0) {
        Write-Host $logs.StdOut
        if ($LogPath) {
            $resolvedLog = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($LogPath)
            [IO.File]::WriteAllText($resolvedLog, $logs.StdOut + "`n", $utf8NoBom)
            Write-Step "Run log written to $resolvedLog"
        }
    } else {
        Write-Step "Could not fetch logs for run ${runId}: $($logs.StdErr)" 'Yellow'
    }
}

if ($status -ne 'Succeeded') {
    $hint = ''
    if (-not $ShowLogs) {
        $hint = " Re-run with -ShowLogs, or: az acr task logs --registry $Registry --run-id $runId --no-format"
    }
    Complete-Run -ExitCode 1 -ErrorMessage "Run $runId finished with status $status.$hint"
}

# --- Digest evidence ----------------------------------------------------------
$tagDigest = Get-TagDigest -Tag $tag
if (-not $tagDigest.Exists -or $tagDigest.Digest -notmatch $digestPattern) {
    Complete-Run -ExitCode 1 -Status 'DigestUnverified' -ErrorMessage "Run $runId succeeded but ${Service}:$tag has no readable digest."
}
$runDigest = Invoke-Az @('acr', 'task', 'show-run', '--registry', $Registry, '--run-id', $runId,
    '--query', "outputImages[?tag=='$tag'].digest | [0]", '--output', 'tsv')
if ($runDigest.ExitCode -eq 0 -and $runDigest.StdOut -and $runDigest.StdOut -ne $tagDigest.Digest) {
    Complete-Run -ExitCode 1 -Status 'DigestMismatch' -ErrorMessage ("Run $runId produced $($runDigest.StdOut) but ${Service}:$tag " +
        "resolves to $($tagDigest.Digest); the tag moved.")
}
if ($ExtraTag) {
    $extraDigest = Get-TagDigest -Tag $ExtraTag
    if (-not $extraDigest.Exists -or $extraDigest.Digest -ne $tagDigest.Digest) {
        Complete-Run -ExitCode 1 -Status 'DigestMismatch' -ErrorMessage "${Service}:$ExtraTag does not resolve to $($tagDigest.Digest)."
    }
}

$receipt.digest = $tagDigest.Digest
$receipt.image = "$loginServer/$Service@$($tagDigest.Digest)"
Write-Step "Run $runId $status -> $($receipt.image)" 'Green'
Complete-Run -ExitCode 0 -Status 'Succeeded'
