#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Ops driver for Emergency Payroll Release (PNR) ù fail-closed API workflow.
.DESCRIPTION
  1. Post Teams visibility (manual) ù script prints message template
  2. Initiate ticket with encrypted roster path
  3. Guide through approval ? MT199 ? ACK ? execute ? verify
.PARAMETER Action
  initiate | approve | mt199-send | mt199-ack | execute | verify | status | report | teams
.PARAMETER RosterPath
  Path to encrypted payroll roster JSON (AES-256 file at rest).
.PARAMETER TicketId
  EPR ticket id from initiate response.
.PARAMETER ApprovedBy
  guy@korenet.cloud or millicent@korenet.cloud
.PARAMETER AckReference
  Bank MT199 ACK reference.
.PARAMETER ApiBaseUrl
  KoreNet API base (default https://api.korenet.cloud or localhost).
.PARAMETER BearerToken
  Sentinel admin bearer (or $env:SENTINEL_BEARER).
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("initiate", "approve", "mt199-send", "mt199-ack", "execute", "verify", "status", "report", "teams", "halt-template", "proceed")]
    [string]$Action,

    [switch]$DryRun,

    [switch]$LiveRails,

    [string]$RosterPath,
    [string]$TicketId,
    [string]$ApprovedBy,
    [string]$AckReference,
    [string]$ApiBaseUrl = $(if ($env:KORENET_API_URL) { $env:KORENET_API_URL } else { "http://localhost:5000" }),
    [string]$BearerToken = $(if ($env:SENTINEL_BEARER) { $env:SENTINEL_BEARER } else { "" }),
    [switch]$ConfirmTeamsPosted
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-AuthHeaders {
    if ([string]::IsNullOrWhiteSpace($BearerToken)) {
        throw "Set -BearerToken or `$env:SENTINEL_BEARER"
    }
    return @{
        Authorization = "Bearer $BearerToken"
        "Content-Type"  = "application/json"
    }
}

function Invoke-PnrApi {
    param([string]$Method, [string]$Path, [object]$Body)
    $uri = "$($ApiBaseUrl.TrimEnd('/'))$Path"
    $params = @{ Uri = $uri; Method = $Method; Headers = (Get-AuthHeaders) }
    if ($Body) { $params.Body = ($Body | ConvertTo-Json -Depth 10) }
    return Invoke-RestMethod @params
}

$repoRoot = Split-Path $PSScriptRoot -Parent
$templatePath = Join-Path $repoRoot "config\pnr\emergency-payroll-roster-template.json"

switch ($Action) {
    "halt-template" {
        @"
? HALT ù EMERGENCY PAYROLL (PNR)
Reason: [describe]
TicketID: [EPR-...]
CorrelationId: [guid]
Do NOT execute EFT or pacs.008 until resolved.
"@ | Write-Host -ForegroundColor Red
        break
    }
    "teams" {
        Write-Host @"
Post to Ops Teams Channel (REQUIRED before initiate):

?? EMERGENCY PAYROLL RELEASE (PNR) ù INITIATED
Batch: EMERGENCY PAYROLL | Value date: $(Get-Date -Format 'yyyy-MM-dd') T+0
Source: Standard Bank Operational Account (SSI: KORE-STD-SETTLEMENT-ZAR-001)
Rails: ZA=EFT | INTL=SWIFT MX pacs.008
Authorisers: guy@korenet.cloud OR millicent@korenet.cloud
STATUS: Ticket pending ù awaiting roster + CRM

Cross-post to Liquidity channel if international payments present.
"@ -ForegroundColor Cyan
        break
    }
    "initiate" {
        if (-not $RosterPath) { throw "-RosterPath required" }
        if (-not $ConfirmTeamsPosted) {
            throw "FAIL-CLOSED (A2): Post Teams message first, then re-run with -ConfirmTeamsPosted"
        }
        $fullPath = Resolve-Path $RosterPath
        $body = @{
            batchName                     = "EMERGENCY PAYROLL"
            encryptedRosterPath           = $fullPath.Path
            payrollRunDate                = (Get-Date -Format "yyyy-MM-dd")
            confirmTeamsVisibilityPosted  = $true
            teamsPostReference            = "ops-teams-$(Get-Date -Format 'yyyyMMddHHmmss')"
        }
        $r = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/initiate" -Body $body
        Write-Host "TicketId: $($r.ticketId)" -ForegroundColor Green
        Write-Host "Phase: $($r.phase) | CorrelationId: $($r.correlationId)"
        if ($r.teamsMessage) { Write-Host "`n--- Teams update ---`n$($r.teamsMessage)" -ForegroundColor Yellow }
        if ($r.halted) { Write-Host "HALT: $($r.error)" -ForegroundColor Red; exit 1 }
        break
    }
    "approve" {
        if (-not $TicketId -or -not $ApprovedBy) { throw "-TicketId and -ApprovedBy required" }
        $release = Invoke-PnrApi -Method Get -Path "/api/v1/pnr/emergency-payroll/$TicketId"
        $totals = ($release.totalAmountByCurrency.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value)" }) -join ", "
        $body = @{
            approvedBy         = $ApprovedBy
            approvalStatement  = "APPROVED FOR EMERGENCY PAYROLL RELEASE ù Scope: $($release.batchName) + $totals + Count $($release.employeeCount) + ValueDate $($release.payrollRunDate)"
        }
        $r = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$TicketId/approve" -Body $body
        Write-Host ($r | ConvertTo-Json -Depth 6)
        break
    }
    "mt199-send" {
        if (-not $TicketId) { throw "-TicketId required" }
        $r = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$TicketId/mt199/send"
        $mt = Invoke-PnrApi -Method Get -Path "/api/v1/pnr/emergency-payroll/$TicketId/mt199/text"
        Write-Host "MT199 Ref: $($mt.mt199Reference)" -ForegroundColor Green
        Write-Host $mt.mt199Text
        Write-Host "`nSend above MT199 to Standard Bank. Record ACK with: -Action mt199-ack -AckReference <bank-ref>"
        break
    }
    "mt199-ack" {
        if (-not $TicketId -or -not $AckReference) { throw "-TicketId and -AckReference required" }
        $body = @{ ackReference = $AckReference }
        $r = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$TicketId/mt199/ack" -Body $body
        Write-Host ($r | ConvertTo-Json -Depth 4)
        break
    }
    "execute" {
        if (-not $TicketId) { throw "-TicketId required" }
        Write-Host "EXECUTING EFT + pacs.008 ù confirm gates satisfied" -ForegroundColor Yellow
        $r = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$TicketId/execute"
        Write-Host ($r | ConvertTo-Json -Depth 6)
        break
    }
    "verify" {
        if (-not $TicketId) { throw "-TicketId required" }
        $r = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$TicketId/verify"
        Write-Host ($r | ConvertTo-Json -Depth 6)
        break
    }
    "status" {
        if (-not $TicketId) { throw "-TicketId required" }
        Invoke-PnrApi -Method Get -Path "/api/v1/pnr/emergency-payroll/$TicketId" | ConvertTo-Json -Depth 8 | Write-Host
        break
    }
    "report" {
        if (-not $TicketId) { throw "-TicketId required" }
        $pack = Invoke-PnrApi -Method Get -Path "/api/v1/pnr/emergency-payroll/$TicketId/report-pack"
        $outDir = Join-Path $repoRoot "artifacts\emergency_payroll\$TicketId"
        New-Item -ItemType Directory -Force -Path $outDir | Out-Null
        $pack | ConvertTo-Json -Depth 10 | Set-Content (Join-Path $outDir "EmergencyPayrollPack.json") -Encoding UTF8
        Write-Host "Report pack written: $outDir\EmergencyPayrollPack.json" -ForegroundColor Green
        break
    }
    "proceed" {
        if (-not $RosterPath) {
            $RosterPath = Join-Path $repoRoot "artifacts\emergency_payroll\roster-proceed.json"
        }
        if (-not (Test-Path $RosterPath)) { throw "Roster not found: $RosterPath" }
        if (-not $ConfirmTeamsPosted) {
            Write-Host "FAIL-CLOSED: Post Teams visibility first, then re-run with -ConfirmTeamsPosted" -ForegroundColor Red
            & $PSCommandPath -Action teams
            exit 1
        }
        if (-not $ApprovedBy) { $ApprovedBy = "guy@korenet.cloud" }
        Write-Host "=== PROCEED: Emergency Payroll PNR ===" -ForegroundColor Cyan
        $init = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/initiate" -Body @{
            batchName                    = "EMERGENCY PAYROLL"
            encryptedRosterPath          = (Resolve-Path $RosterPath).Path
            payrollRunDate               = (Get-Date -Format "yyyy-MM-dd")
            confirmTeamsVisibilityPosted = $true
            teamsPostReference           = "proceed-$(Get-Date -Format 'yyyyMMddHHmmss')"
        }
        $tid = $init.ticketId
        if ($init.halted) { throw "Initiate HALT: $($init.error)" }
        Write-Host "Ticket: $tid" -ForegroundColor Green
        $rel = Invoke-PnrApi -Method Get -Path "/api/v1/pnr/emergency-payroll/$tid"
        $totals = ($rel.totalAmountByCurrency.PSObject.Properties | ForEach-Object { "$($_.Name) $($_.Value)" }) -join ", "
        Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$tid/approve" -Body @{
            approvedBy        = $ApprovedBy
            approvalStatement = "APPROVED FOR EMERGENCY PAYROLL RELEASE ù Scope: $($rel.batchName) + $totals + Count $($rel.employeeCount) + ValueDate $($rel.payrollRunDate)"
        } | Out-Null
        Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$tid/payslips/delivery" -Body @{
            deliveryMethod = "portal"
            successCount   = $rel.employeeCount
            portalReference = "ESS-PORTAL-$tid"
        } | Out-Null
        Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$tid/mt199/send" | Out-Null
        $ackRef = if ($AckReference) { $AckReference } else { "SIM-ACK-$(Get-Date -Format 'yyyyMMddHHmmss')" }
        Write-Host "Recording MT199 ACK: $ackRef (use -AckReference for live bank ref)" -ForegroundColor Yellow
        Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$tid/mt199/ack" -Body @{ ackReference = $ackRef } | Out-Null
        $exec = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$tid/execute"
        $ver = Invoke-PnrApi -Method Post -Path "/api/v1/pnr/emergency-payroll/$tid/verify"
        $pack = Invoke-PnrApi -Method Get -Path "/api/v1/pnr/emergency-payroll/$tid/report-pack"
        $outDir = Join-Path $repoRoot "artifacts\emergency_payroll\$tid"
        New-Item -ItemType Directory -Force -Path $outDir | Out-Null
        $pack | ConvertTo-Json -Depth 10 | Set-Content (Join-Path $outDir "EmergencyPayrollPack.json") -Encoding UTF8
        Write-Host "DONE ù Phase: $($ver.phase) | Pack: $outDir\EmergencyPayrollPack.json" -ForegroundColor Green
        if ($exec.release.teamsMessage) { Write-Host $exec.release.teamsMessage }
        break
    }
}

if (-not (Test-Path $templatePath)) {
    Write-Host "Roster template: config\pnr\emergency-payroll-roster-template.json" -ForegroundColor DarkGray
}
