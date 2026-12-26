<#
.SYNOPSIS
    Deploys the KoreNet eSIM SM-DP+ download-server Settings Catalog policy to Intune via Microsoft Graph.

.DESCRIPTION
    Creates the Windows 11 eSIM download-server configuration policy and optionally assigns it
    to a target device group. Requires Graph consent for DeviceManagementConfiguration.ReadWrite.All.

.PARAMETER SmdpFqdn
    The carrier/aggregator SM-DP+ FQDN (bare hostname, no scheme/path) — the same host as
    KoreNet eSIM:SMDPEndpoint / ESIM_SMDP_ENDPOINT.

.PARAMETER TargetGroupId
    Optional Entra ID group object ID of eSIM-capable Windows 11 devices to assign the policy to.

.EXAMPLE
    ./Deploy-KoreNetIntuneESIM.ps1 -SmdpFqdn "smdp.example-operator.com" -TargetGroupId "00000000-0000-0000-0000-000000000000"
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')]
    [string]$SmdpFqdn,

    [Parameter(Mandatory = $false)]
    [string]$TargetGroupId
)

$ErrorActionPreference = 'Stop'

if (-not (Get-Module -ListAvailable -Name Microsoft.Graph.DeviceManagement)) {
    throw "Microsoft.Graph.DeviceManagement module not installed. Run: Install-Module Microsoft.Graph.DeviceManagement -Scope CurrentUser"
}

Connect-MgGraph -Scopes 'DeviceManagementConfiguration.ReadWrite.All' -NoWelcome

$policyBody = @{
    name         = 'KoreNet eSIM - SM-DP+ Download Server'
    description  = "SM-DP+ download server ($SmdpFqdn) for EID-authenticated eSIM provisioning. KoreNet eSIM service remains lifecycle control plane."
    platforms    = 'windows10'
    technologies = 'mdm'
    settings     = @(
        @{
            settingInstance = @{
                '@odata.type'       = '#microsoft.graph.deviceManagementConfigurationSimpleSettingInstance'
                settingDefinitionId = 'device_vendor_msft_euiccs_{euicc}_downloadservers_{servername}'
                simpleSettingValue  = @{
                    '@odata.type' = '#microsoft.graph.deviceManagementConfigurationStringSettingValue'
                    value         = $SmdpFqdn
                }
            }
        }
    )
} | ConvertTo-Json -Depth 10

if ($PSCmdlet.ShouldProcess("Intune", "Create eSIM download-server policy for $SmdpFqdn")) {
    $policy = Invoke-MgGraphRequest -Method POST `
        -Uri 'https://graph.microsoft.com/beta/deviceManagement/configurationPolicies' `
        -Body $policyBody -ContentType 'application/json'

    Write-Host "Policy created: $($policy.id) — $($policy.name)"

    if ($TargetGroupId) {
        $assignBody = @{
            assignments = @(
                @{
                    target = @{
                        '@odata.type' = '#microsoft.graph.groupAssignmentTarget'
                        groupId       = $TargetGroupId
                    }
                }
            )
        } | ConvertTo-Json -Depth 5

        Invoke-MgGraphRequest -Method POST `
            -Uri "https://graph.microsoft.com/beta/deviceManagement/configurationPolicies/$($policy.id)/assign" `
            -Body $assignBody -ContentType 'application/json'

        Write-Host "Assigned to group $TargetGroupId"
    }

    Write-Host "`nNext steps:"
    Write-Host "  1. Confirm device EIDs are staged on the SM-DP+ by the carrier/aggregator."
    Write-Host "  2. Monitor discovery/download per device (eUICCs CSP ErrorDetail nodes)."
    Write-Host "  3. Manage lifecycle post-activation via KoreNet eSIM API (esim.korenet.cloud)."
}
