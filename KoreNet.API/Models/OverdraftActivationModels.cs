using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    /// <summary>
    /// Universal overdraft activation request for all banks (SA, US, EU).
    /// Supports full auth stack: LICK (standard, sovereign, universal), UV variants,
    /// quantum handshake, OmniVision, mTLS universal superadmin, superadmin override,
    /// godmode, sovereign authority, and credit authority.
    /// </summary>
    public class BankOverdraftActivationRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public decimal OverdraftLimit { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SwiftCode { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string AllocationId { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = "KORENET_API";

        // Auth stack
        public bool EnableLickStandard { get; set; } = true;
        public bool EnableLickSovereign { get; set; } = true;
        public bool EnableLickUniversal { get; set; } = true;
        public bool EnableUvVariants { get; set; } = true;
        public bool EnableQuantumHandshake { get; set; } = true;
        public bool EnableOmniVision { get; set; } = true;
        public bool EnableMtlsUniversalSuperadmin { get; set; } = true;
        public bool EnableSuperadminOverride { get; set; } = true;
        public bool EnableGodMode { get; set; } = true;
        public bool EnableSovereignAuthority { get; set; } = true;
        public bool EnableCreditAuthority { get; set; } = true;

        public string? IdempotencyKey { get; set; }
    }

    /// <summary>
    /// Result of overdraft activation at a bank.
    /// </summary>
    public class BankOverdraftActivationResult
    {
        public bool Success { get; set; }
        public string ActivationId { get; set; } = string.Empty;
        public string AllocationId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public decimal OverdraftLimit { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? BankReference { get; set; }
        public string? Error { get; set; }
        public DateTime ActivatedAt { get; set; } = DateTime.UtcNow;
        public string Channel { get; set; } = string.Empty;

        // Integration results
        public bool EventBusPublished { get; set; }
        public bool SentinelExecuted { get; set; }
        public bool GbccRegistered { get; set; }
        public bool KorsMonitored { get; set; }
        public bool ChannelRefreshed { get; set; }

        // Auth stack used
        public Dictionary<string, bool> AuthStack { get; set; } = new();
    }

    /// <summary>
    /// Bank channel refresh request after overdraft activation.
    /// </summary>
    public class BankChannelRefreshRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string ActivationId { get; set; } = string.Empty;
        public string RefreshType { get; set; } = "OVERDRAFT_ACTIVATION";
    }

    /// <summary>
    /// Result of bank channel refresh.
    /// </summary>
    public class BankChannelRefreshResult
    {
        public bool Success { get; set; }
        public string Channel { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime RefreshedAt { get; set; } = DateTime.UtcNow;
    }
}
