// InstitutionalAPIModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 9: Institutional API Layer
// Ledger-as-a-Service, Treasury-as-a-Service, Compliance-as-a-Service, Capital-as-a-Service
// Third parties must be sandboxed, ring-fenced, prevented from causing contagion

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.InstitutionalAPILayer.Models;

#region Enums

public enum ServiceType { Ledger, Treasury, Compliance, Capital }
public enum TenantStatus { Active, Suspended, Terminated, Onboarding }
public enum IsolationLevel { Full, Partial, Shared }
public enum RateLimitType { Requests, Volume, Transactions }

#endregion

#region Tenant & Sandbox Models

public class InstitutionalTenant
{
    public string TenantId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TenantName { get; set; } = string.Empty;
    public string LegalEntityId { get; set; } = string.Empty;
    public TenantStatus Status { get; set; }
    public IsolationLevel Isolation { get; set; }
    public DateTime OnboardedAt { get; set; }
    public List<ServiceType> EnabledServices { get; set; } = new();
    public TenantLimits Limits { get; set; } = new();
    public TenantRingFence RingFence { get; set; } = new();
}

public class TenantLimits
{
    public decimal MaxTransactionAmount { get; set; }
    public decimal DailyVolumeLimit { get; set; }
    public int RequestsPerMinute { get; set; }
    public int ConcurrentConnections { get; set; }
    public decimal MaxExposure { get; set; }
}

public class TenantRingFence
{
    public string RingFenceId { get; set; } = string.Empty;
    public decimal AllocatedCapital { get; set; }
    public decimal MaxLossAbsorption { get; set; }
    public bool ContagionPrevented { get; set; }
    public List<string> IsolatedResources { get; set; } = new();
}

public class SandboxState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public int TotalTenants { get; set; }
    public int ActiveTenants { get; set; }
    public decimal TotalAllocatedCapital { get; set; }
    public bool AllTenantsIsolated { get; set; }
    public bool NoContagionRisk { get; set; }
    public List<InstitutionalTenant> Tenants { get; set; } = new();
}

#endregion

#region Ledger-as-a-Service

public class LedgerServiceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public int TotalLedgers { get; set; }
    public int ActiveLedgers { get; set; }
    public decimal TotalLedgerVolume { get; set; }
    public List<TenantLedger> Ledgers { get; set; } = new();
}

public class TenantLedger
{
    public string LedgerId { get; set; } = string.Empty;
    public string TenantId { get; set; } = string.Empty;
    public string LedgerName { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public int TransactionCount { get; set; }
    public DateTime CreatedAt { get; set; }
    public bool IsIsolated { get; set; }
}

#endregion

#region Treasury-as-a-Service

public class TreasuryServiceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public int TotalTreasuryAccounts { get; set; }
    public decimal TotalAUM { get; set; }
    public decimal TotalLiquidity { get; set; }
    public List<TenantTreasury> Treasuries { get; set; } = new();
}

public class TenantTreasury
{
    public string TreasuryId { get; set; } = string.Empty;
    public string TenantId { get; set; } = string.Empty;
    public decimal CashBalance { get; set; }
    public decimal InvestedBalance { get; set; }
    public decimal AvailableLiquidity { get; set; }
    public List<string> EnabledCurrencies { get; set; } = new();
    public bool IsRingFenced { get; set; }
}

#endregion

#region Compliance-as-a-Service

public class ComplianceServiceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public int TotalScreenings { get; set; }
    public int PassedScreenings { get; set; }
    public int FailedScreenings { get; set; }
    public decimal ComplianceRate { get; set; }
    public List<TenantCompliance> TenantCompliances { get; set; } = new();
}

public class TenantCompliance
{
    public string ComplianceId { get; set; } = string.Empty;
    public string TenantId { get; set; } = string.Empty;
    public bool KYCComplete { get; set; }
    public bool AMLCleared { get; set; }
    public bool SanctionsCleared { get; set; }
    public DateTime LastScreeningDate { get; set; }
    public string RiskRating { get; set; } = string.Empty;
}

#endregion

#region Capital-as-a-Service

public class CapitalServiceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalCapitalProvided { get; set; }
    public decimal TotalCapitalUtilized { get; set; }
    public decimal TotalCapitalAvailable { get; set; }
    public List<TenantCapital> TenantCapitals { get; set; } = new();
}

public class TenantCapital
{
    public string CapitalId { get; set; } = string.Empty;
    public string TenantId { get; set; } = string.Empty;
    public decimal AllocatedCapital { get; set; }
    public decimal UtilizedCapital { get; set; }
    public decimal AvailableCapital { get; set; }
    public decimal CostOfCapital { get; set; }
    public bool IsRingFenced { get; set; }
}

#endregion

#region Institutional API Layer State

public class InstitutionalAPILayerState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public SandboxState SandboxState { get; set; } = new();
    public LedgerServiceState LedgerState { get; set; } = new();
    public TreasuryServiceState TreasuryState { get; set; } = new();
    public ComplianceServiceState ComplianceState { get; set; } = new();
    public CapitalServiceState CapitalState { get; set; } = new();
    
    public bool AllTenantsSandboxed { get; set; }
    public bool AllTenantsRingFenced { get; set; }
    public bool NoContagionRisk { get; set; }
    public bool SystemSurvivesAnyTenantFailure { get; set; }
    
    public List<InstitutionalAPIAlert> Alerts { get; set; } = new();
}

public class InstitutionalAPIAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string TenantId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
}

#endregion
