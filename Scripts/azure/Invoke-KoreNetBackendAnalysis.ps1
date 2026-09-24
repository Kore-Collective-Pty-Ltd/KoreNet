# ============================================================
# KoreNet Azure Backend Analysis Script
# Purpose: Collect evidence for backend/DNS/site health review
# Mode: READ-ONLY (no Azure changes are made)
# Prepared for: Bryan / KoreNet Investigation
# Includes: Error logging, transcript, timestamped evidence
# ============================================================

# -----------------------------
# 1. Required Variables
# -----------------------------
$SubscriptionId = "<SUBSCRIPTION-ID>"
$ApplicationGatewayResourceGroup = "<APP-GATEWAY-RESOURCE-GROUP>"
$ApplicationGatewayName = "<APPLICATION-GATEWAY-NAME>"
$PrivateDnsResourceGroup = "<PRIVATE-DNS-RESOURCE-GROUP>"

$PrivateDnsZones = @(
    "internal.korenet.cloud",
    "privatelink.database.windows.net",
    "privatelink.vaultcore.azure.net"
)

$StartTime = (Get-Date).AddDays(-7)
$EndTime = Get-Date
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$OutputFolder = "KoreNet-Azure-Backend-Analysis-$Timestamp"
New-Item -ItemType Directory -Path $OutputFolder -Force | Out-Null

$ErrorLog = "$OutputFolder\Errors.log"
$RunLog = "$OutputFolder\RunLog.txt"
$TranscriptLog = "$OutputFolder\PowerShell-Transcript.txt"

# -----------------------------
# 2. Logging Functions
# -----------------------------
function Write-RunLog {
    param (
        [string]$Message
    )
    $Line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') | INFO  | $Message"
    Write-Host $Line
    $Line | Out-File $RunLog -Append
}

function Write-ErrorLog {
    param (
        [string]$Step,
        [object]$ErrorObject
    )
    $Line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') | ERROR | Step: $Step"
    $Line | Out-File $ErrorLog -Append
    if ($ErrorObject) {
        "Message: $($ErrorObject.Exception.Message)" | Out-File $ErrorLog -Append
        "Category: $($ErrorObject.CategoryInfo)" | Out-File $ErrorLog -Append
        "Target: $($ErrorObject.TargetObject)" | Out-File $ErrorLog -Append
        "ScriptStackTrace: $($ErrorObject.ScriptStackTrace)" | Out-File $ErrorLog -Append
        "Full Error:" | Out-File $ErrorLog -Append
        $ErrorObject | Format-List * | Out-File $ErrorLog -Append
    }
    "------------------------------------------------------------" | Out-File $ErrorLog -Append
}

Start-Transcript -Path $TranscriptLog -Force

Write-RunLog "Output folder created: $OutputFolder"
Write-RunLog "Error log initialized: $ErrorLog"

# -----------------------------
# 3. Connect to Azure
# -----------------------------
try {
    Write-RunLog "Connecting to Azure..."
    Connect-AzAccount -ErrorAction Stop
    Write-RunLog "Setting Azure context..."
    Set-AzContext -SubscriptionId $SubscriptionId -ErrorAction Stop
    Write-RunLog "Azure context set to subscription: $SubscriptionId"
}
catch {
    Write-ErrorLog -Step "Azure Login / Set Context" -ErrorObject $_
    Write-RunLog "Fatal: Could not connect to Azure or set subscription context."
    Stop-Transcript
    throw
}

# -----------------------------
# 4. Load Application Gateway
# -----------------------------
try {
    Write-RunLog "Loading Application Gateway: $ApplicationGatewayName"
    $AppGw = Get-AzApplicationGateway `
        -Name $ApplicationGatewayName `
        -ResourceGroupName $ApplicationGatewayResourceGroup `
        -ErrorAction Stop
    $AppGw | Format-List * | Out-File "$OutputFolder\ApplicationGateway-FullConfig.txt"
    Write-RunLog "Application Gateway configuration exported."
}
catch {
    Write-ErrorLog -Step "Load Application Gateway" -ErrorObject $_
    Write-RunLog "Failed to load Application Gateway. Continuing with DNS checks where possible."
}

# -----------------------------
# 5. Get Backend Health
# -----------------------------
try {
    if ($null -ne $AppGw) {
        Write-RunLog "Collecting Application Gateway backend health..."
        $BackendHealth = Get-AzApplicationGatewayBackendHealth `
            -ApplicationGateway $AppGw `
            -ErrorAction Stop
        $BackendHealth | Format-List * | Out-File "$OutputFolder\BackendHealth-Full.txt"
        Write-RunLog "Backend health exported."
    }
    else {
        Write-RunLog "Skipped backend health because Application Gateway was not loaded."
    }
}
catch {
    Write-ErrorLog -Step "Get Backend Health" -ErrorObject $_
    Write-RunLog "Failed to collect backend health."
}

# -----------------------------
# 6. Backend Health Summary
# -----------------------------
try {
    if ($null -ne $BackendHealth) {
        Write-RunLog "Creating backend health summary..."
        $SummaryFile = "$OutputFolder\BackendHealth-Summary.txt"
        "====================================================" | Out-File $SummaryFile
        "KoreNet Backend Health Summary" | Out-File $SummaryFile -Append
        "Generated: $(Get-Date)" | Out-File $SummaryFile -Append
        "====================================================" | Out-File $SummaryFile -Append
        "" | Out-File $SummaryFile -Append

        $BackendHealth.BackendAddressPools | ForEach-Object {
            $Pool = $_
            "Backend Pool:" | Out-File $SummaryFile -Append
            $Pool.BackendAddressPool.Id | Out-File $SummaryFile -Append
            "" | Out-File $SummaryFile -Append

            $Pool.BackendHttpSettingsCollection | ForEach-Object {
                $Setting = $_
                "HTTP Setting:" | Out-File $SummaryFile -Append
                $Setting.BackendHttpSettings.Id | Out-File $SummaryFile -Append
                "" | Out-File $SummaryFile -Append

                $Setting.Servers | ForEach-Object {
                    "Backend Address: $($_.Address)" | Out-File $SummaryFile -Append
                    "Health: $($_.Health)" | Out-File $SummaryFile -Append
                    "Health Probe Log: $($_.HealthProbeLog)" | Out-File $SummaryFile -Append
                    "----------------------------------------" | Out-File $SummaryFile -Append
                }
            }
            "" | Out-File $SummaryFile -Append
        }
        Write-RunLog "Backend health summary exported."
    }
}
catch {
    Write-ErrorLog -Step "Create Backend Health Summary" -ErrorObject $_
    Write-RunLog "Failed to create backend health summary."
}

# -----------------------------
# 7. Export Gateway Components
# -----------------------------
try {
    if ($null -ne $AppGw) {
        Write-RunLog "Exporting backend pools..."
        $AppGw.BackendAddressPools | Format-List * | Out-File "$OutputFolder\BackendPools.txt"

        Write-RunLog "Exporting backend HTTP settings..."
        $AppGw.BackendHttpSettingsCollection | Format-List * | Out-File "$OutputFolder\BackendHttpSettings.txt"

        Write-RunLog "Exporting health probes..."
        $AppGw.Probes | Format-List * | Out-File "$OutputFolder\HealthProbes.txt"

        Write-RunLog "Exporting listeners..."
        $AppGw.HttpListeners | Format-List * | Out-File "$OutputFolder\HttpListeners.txt"

        Write-RunLog "Exporting routing rules..."
        $AppGw.RequestRoutingRules | Format-List * | Out-File "$OutputFolder\RoutingRules.txt"

        Write-RunLog "Application Gateway component exports completed."
    }
}
catch {
    Write-ErrorLog -Step "Export Gateway Components" -ErrorObject $_
    Write-RunLog "Failed while exporting one or more gateway components."
}

# -----------------------------
# 8. Check Private DNS Zones
# -----------------------------
foreach ($Zone in $PrivateDnsZones) {
    $SafeZoneName = $Zone.Replace(".", "-")
    try {
        Write-RunLog "Checking Private DNS Zone: $Zone"
        $ZoneInfo = Get-AzPrivateDnsZone `
            -ResourceGroupName $PrivateDnsResourceGroup `
            -Name $Zone `
            -ErrorAction Stop
        $ZoneInfo | Format-List * | Out-File "$OutputFolder\PrivateDNS-$SafeZoneName-ZoneInfo.txt"

        Write-RunLog "Exporting VNet links for zone: $Zone"
        $Links = Get-AzPrivateDnsVirtualNetworkLink `
            -ResourceGroupName $PrivateDnsResourceGroup `
            -ZoneName $Zone `
            -ErrorAction Stop
        $Links | Format-List * | Out-File "$OutputFolder\PrivateDNS-$SafeZoneName-VNetLinks.txt"

        Write-RunLog "Exporting records for zone: $Zone"
        $Records = Get-AzPrivateDnsRecordSet `
            -ResourceGroupName $PrivateDnsResourceGroup `
            -ZoneName $Zone `
            -ErrorAction Stop
        $Records | Format-List * | Out-File "$OutputFolder\PrivateDNS-$SafeZoneName-Records.txt"

        Write-RunLog "Private DNS evidence exported for zone: $Zone"
    }
    catch {
        Write-ErrorLog -Step "Private DNS Zone Check: $Zone" -ErrorObject $_
        Write-RunLog "Warning: Could not fully check Private DNS zone: $Zone"
        "Failed to collect data for zone: $Zone" | Out-File "$OutputFolder\PrivateDNS-$SafeZoneName-ERROR.txt"
        $_ | Format-List * | Out-File "$OutputFolder\PrivateDNS-$SafeZoneName-ERROR.txt" -Append
    }
}

# -----------------------------
# 9. Export Azure Activity Log
# -----------------------------
try {
    Write-RunLog "Collecting Azure Activity Log from $StartTime to $EndTime..."
    $ActivityLog = Get-AzActivityLog `
        -StartTime $StartTime `
        -EndTime $EndTime `
        -ErrorAction Stop
    $ActivityLog | Format-List * | Out-File "$OutputFolder\AzureActivityLog-Last7Days.txt"
    Write-RunLog "Azure Activity Log exported."
}
catch {
    Write-ErrorLog -Step "Export Azure Activity Log" -ErrorObject $_
    Write-RunLog "Failed to export Azure Activity Log."
}

# -----------------------------
# 10. Potential Findings Scan
# -----------------------------
try {
    Write-RunLog "Creating potential findings scan..."
    $FindingsFile = "$OutputFolder\PotentialFindings.txt"
    "====================================================" | Out-File $FindingsFile
    "Potential Findings Scan" | Out-File $FindingsFile -Append
    "Generated: $(Get-Date)" | Out-File $FindingsFile -Append
    "====================================================" | Out-File $FindingsFile -Append
    "" | Out-File $FindingsFile -Append

    $Patterns = "DNS Resolution Failed|Unhealthy|Connection Refused|Timeout|HTTP 503|HTTP 500|Certificate|Failed|Error|Refused|Unavailable|NXDOMAIN|Host not found"

    Get-ChildItem $OutputFolder -Filter *.txt | ForEach-Object {
        $File = $_.FullName
        $FoundMatches = Select-String `
            -Path $File `
            -Pattern $Patterns `
            -CaseSensitive:$false

        if ($FoundMatches) {
            "====================================================" | Out-File $FindingsFile -Append
            "File: $($_.Name)" | Out-File $FindingsFile -Append
            "====================================================" | Out-File $FindingsFile -Append
            $FoundMatches | ForEach-Object {
                "Line $($_.LineNumber): $($_.Line)" | Out-File $FindingsFile -Append
            }
            "" | Out-File $FindingsFile -Append
        }
    }
    Write-RunLog "Potential findings file created."
}
catch {
    Write-ErrorLog -Step "Potential Findings Scan" -ErrorObject $_
    Write-RunLog "Failed to create potential findings scan."
}

# -----------------------------
# 11. Final Error Summary
# -----------------------------
try {
    $FinalSummary = "$OutputFolder\FinalSummary.txt"
    "====================================================" | Out-File $FinalSummary
    "KoreNet Azure Backend Analysis Final Summary" | Out-File $FinalSummary -Append
    "Generated: $(Get-Date)" | Out-File $FinalSummary -Append
    "====================================================" | Out-File $FinalSummary -Append
    "" | Out-File $FinalSummary -Append

    if (Test-Path $ErrorLog) {
        $ErrorCount = (Select-String -Path $ErrorLog -Pattern "ERROR").Count
    }
    else {
        $ErrorCount = 0
    }

    "Output Folder: $OutputFolder" | Out-File $FinalSummary -Append
    "Errors Logged: $ErrorCount" | Out-File $FinalSummary -Append
    "" | Out-File $FinalSummary -Append
    "Primary files to review:" | Out-File $FinalSummary -Append
    "1. BackendHealth-Summary.txt" | Out-File $FinalSummary -Append
    "2. PotentialFindings.txt" | Out-File $FinalSummary -Append
    "3. Errors.log" | Out-File $FinalSummary -Append
    "4. PrivateDNS-*-VNetLinks.txt" | Out-File $FinalSummary -Append
    "5. BackendPools.txt" | Out-File $FinalSummary -Append
    "6. HealthProbes.txt" | Out-File $FinalSummary -Append

    Write-RunLog "Final summary created."
}
catch {
    Write-ErrorLog -Step "Create Final Summary" -ErrorObject $_
}

# -----------------------------
# 12. Compress Evidence Folder
# -----------------------------
try {
    Write-RunLog "Compressing evidence folder..."
    $ZipFile = "$OutputFolder.zip"
    Compress-Archive `
        -Path $OutputFolder `
        -DestinationPath $ZipFile `
        -Force `
        -ErrorAction Stop
    Write-RunLog "Evidence compressed to: $ZipFile"
}
catch {
    Write-ErrorLog -Step "Compress Evidence Folder" -ErrorObject $_
    Write-RunLog "Failed to compress evidence folder."
}

# -----------------------------
# 13. Complete
# -----------------------------
Write-RunLog "===================================================="
Write-RunLog "Analysis complete."
Write-RunLog "Evidence folder: $OutputFolder"
Write-RunLog "Zip file: $ZipFile"
Write-RunLog "===================================================="

Write-Host ""
Write-Host "Please send back these files first:"
Write-Host "1. BackendHealth-Summary.txt"
Write-Host "2. PotentialFindings.txt"
Write-Host "3. Errors.log"
Write-Host "4. PrivateDNS-*-VNetLinks.txt"
Write-Host "5. BackendPools.txt"
Write-Host "6. HealthProbes.txt"
Write-Host "7. FinalSummary.txt"
Write-Host ""

Stop-Transcript
