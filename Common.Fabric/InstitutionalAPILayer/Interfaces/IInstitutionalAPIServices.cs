// IInstitutionalAPIServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 9: Institutional API Layer Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.InstitutionalAPILayer.Models;

namespace Common.Fabric.InstitutionalAPILayer.Interfaces;

public interface ITenantSandboxService
{
    Task<SandboxState> GetSandboxStateAsync(CancellationToken ct = default);
    Task<InstitutionalTenant> GetTenantAsync(string tenantId, CancellationToken ct = default);
    Task<bool> IsTenantIsolatedAsync(string tenantId, CancellationToken ct = default);
    Task<bool> CanTenantFailureAffectSystemAsync(string tenantId, CancellationToken ct = default);
    Task<bool> SuspendTenantAsync(string tenantId, string reason, CancellationToken ct = default);
}

public interface ILedgerAsAService
{
    Task<LedgerServiceState> GetLedgerStateAsync(CancellationToken ct = default);
    Task<TenantLedger> CreateLedgerAsync(string tenantId, string ledgerName, CancellationToken ct = default);
    Task<decimal> GetBalanceAsync(string ledgerId, CancellationToken ct = default);
    Task<bool> PostEntryAsync(string ledgerId, decimal amount, string description, CancellationToken ct = default);
}

public interface ITreasuryAsAService
{
    Task<TreasuryServiceState> GetTreasuryStateAsync(CancellationToken ct = default);
    Task<TenantTreasury> GetTenantTreasuryAsync(string tenantId, CancellationToken ct = default);
    Task<decimal> GetAvailableLiquidityAsync(string tenantId, CancellationToken ct = default);
    Task<bool> TransferFundsAsync(string tenantId, decimal amount, string currency, CancellationToken ct = default);
}

public interface IComplianceAsAService
{
    Task<ComplianceServiceState> GetComplianceStateAsync(CancellationToken ct = default);
    Task<TenantCompliance> GetTenantComplianceAsync(string tenantId, CancellationToken ct = default);
    Task<bool> ScreenTransactionAsync(string tenantId, string transactionId, CancellationToken ct = default);
    Task<bool> IsTenantCompliantAsync(string tenantId, CancellationToken ct = default);
}

public interface ICapitalAsAService
{
    Task<CapitalServiceState> GetCapitalStateAsync(CancellationToken ct = default);
    Task<TenantCapital> GetTenantCapitalAsync(string tenantId, CancellationToken ct = default);
    Task<decimal> GetAvailableCapitalAsync(string tenantId, CancellationToken ct = default);
    Task<bool> AllocateCapitalAsync(string tenantId, decimal amount, CancellationToken ct = default);
}

public interface IInstitutionalAPILayerService
{
    Task<InstitutionalAPILayerState> AssessAPILayerAsync(CancellationToken ct = default);
    Task<bool> AreAllTenantsSandboxedAsync(CancellationToken ct = default);
    Task<bool> DoesSystemSurviveAnyTenantFailureAsync(CancellationToken ct = default);
    Task<List<InstitutionalAPIAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
}
