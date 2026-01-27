// ISurvivableDataAccess.cs
// Version 7.7.7 - Survivable Financial Operating System
// Data Access Interface for Production Database Queries
// PRODUCTION CODE - No mocks, no stubs, no simulations

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.SurvivableFinancialOS.Data;

/// <summary>
/// Data access interface for the Survivable Financial Operating System.
/// This interface abstracts database operations and must be implemented
/// by the consuming application (e.g., KoreNet.API) which has access to FabricDbContext.
/// All methods return real production data - no mocks or simulations.
/// </summary>
public interface ISurvivableDataAccess
{
    // === Vault Operations ===
    Task<decimal> GetTotalVaultBalanceAsync(CancellationToken ct = default);
    Task<decimal> GetVaultBalanceByTypeAsync(string[] vaultTypes, CancellationToken ct = default);
    Task<decimal> GetVaultBalanceByCurrencyAsync(string[] currencies, CancellationToken ct = default);
    Task<decimal> GetUnlockedVaultBalanceAsync(CancellationToken ct = default);
    Task<decimal> GetLockedVaultBalanceAsync(CancellationToken ct = default);
    Task<int> GetVaultCountAsync(CancellationToken ct = default);
    Task<List<VaultSummary>> GetVaultSummariesAsync(CancellationToken ct = default);
    
    // === Payment Operations ===
    Task<decimal> GetPendingPaymentsTotalAsync(CancellationToken ct = default);
    Task<decimal> GetCompletedPaymentsTotalAsync(CancellationToken ct = default);
    Task<int> GetPaymentCountByStateAsync(string[] states, CancellationToken ct = default);
    Task<decimal> GetPaymentVolumeByStateAsync(string[] states, CancellationToken ct = default);
    Task<List<PaymentSummary>> GetRecentPaymentsAsync(int count, CancellationToken ct = default);
    
    // === Settlement Operations ===
    Task<decimal> GetSettledTransactionsTotalAsync(CancellationToken ct = default);
    Task<decimal> GetPendingSettlementsTotalAsync(CancellationToken ct = default);
    Task<int> GetSettlementCountAsync(CancellationToken ct = default);
    Task<int> GetFinalizedTransactionCountAsync(CancellationToken ct = default);
    Task<long> GetSettledTransactionCountAsync(CancellationToken ct = default);
    Task<long> GetPendingSettlementCountAsync(CancellationToken ct = default);
    Task<decimal> GetSettledPaymentsTotalAsync(CancellationToken ct = default);
    Task<decimal> GetSettledSettlementsTotalAsync(CancellationToken ct = default);
    
    // === Credit & Capital Operations ===
    Task<decimal> GetTotalCreditLinesAsync(CancellationToken ct = default);
    Task<decimal> GetUtilizedCreditAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableCreditAsync(CancellationToken ct = default);
    Task<List<CreditLineSummary>> GetCreditLineSummariesAsync(CancellationToken ct = default);
    
    // === Bond Operations ===
    Task<decimal> GetTotalBondValueAsync(CancellationToken ct = default);
    Task<decimal> GetActiveBondValueAsync(CancellationToken ct = default);
    Task<int> GetBondCountAsync(CancellationToken ct = default);
    Task<decimal> GetActiveBondsTotalAsync(CancellationToken ct = default);
    
    // === Credit Line Operations ===
    Task<decimal> GetActiveCreditLinesTotalAsync(CancellationToken ct = default);
    
    // === Nostro/Vostro Operations ===
    Task<decimal> GetTotalNostroBalanceAsync(CancellationToken ct = default);
    Task<decimal> GetNostroBalanceByCurrencyAsync(string currency, CancellationToken ct = default);
    Task<List<NostroSummary>> GetNostroSummariesAsync(CancellationToken ct = default);
    
    // === Bank Profile Operations ===
    Task<int> GetActiveBankProfileCountAsync(CancellationToken ct = default);
    Task<List<BankProfileSummary>> GetBankProfileSummariesAsync(CancellationToken ct = default);
    
    // === Crypto Operations ===
    Task<decimal> GetTotalCryptoBalanceAsync(CancellationToken ct = default);
    Task<decimal> GetCryptoBalanceBySymbolAsync(string symbol, CancellationToken ct = default);
    Task<List<CryptoBalanceSummary>> GetCryptoBalanceSummariesAsync(CancellationToken ct = default);
    
    // === Counterparty Operations ===
    Task<decimal> GetCounterpartyExposureAsync(string counterpartyId, CancellationToken ct = default);
    Task<decimal> GetTotalCounterpartyExposureAsync(CancellationToken ct = default);
    Task<List<CounterpartyExposureSummary>> GetCounterpartyExposureSummariesAsync(CancellationToken ct = default);
    
    // === Infrastructure Operations ===
    Task<bool> IsEventSourcingEnabledAsync(CancellationToken ct = default);
    Task<bool> IsDeterministicReplayEnabledAsync(CancellationToken ct = default);
    Task<bool> IsColdStartRecoveryEnabledAsync(CancellationToken ct = default);
    Task<Dictionary<string, bool>> GetComponentHealthStatusAsync(CancellationToken ct = default);
    
    // === Audit & Compliance Operations ===
    Task<int> GetAuditTrailCountAsync(CancellationToken ct = default);
    Task<DateTime?> GetLastAuditTimestampAsync(CancellationToken ct = default);
    Task<bool> IsComplianceCurrentAsync(CancellationToken ct = default);
    Task<long> GetAuditEventCountAsync(CancellationToken ct = default);
    
    // === Infrastructure Health Operations ===
    Task<bool> CanConnectAsync(CancellationToken ct = default);
    
    // === Tenant Operations (for Institutional API Layer) ===
    Task<int> GetActiveTenantCountAsync(CancellationToken ct = default);
    Task<List<TenantSummary>> GetTenantSummariesAsync(CancellationToken ct = default);
    Task<decimal> GetTenantAllocatedCapitalAsync(string tenantId, CancellationToken ct = default);
    
    // === Fee & Revenue Operations ===
    Task<decimal> GetTotalAccruedFeesAsync(CancellationToken ct = default);
    Task<decimal> GetTotalCollectedFeesAsync(CancellationToken ct = default);
    Task<decimal> GetTotalRevenueAsync(CancellationToken ct = default);
    Task<decimal> GetRecognizedRevenueAsync(CancellationToken ct = default);
    
    // === Interest Operations ===
    Task<decimal> GetTotalInterestIncomeAsync(CancellationToken ct = default);
    Task<decimal> GetTotalInterestExpenseAsync(CancellationToken ct = default);
    Task<decimal> GetNetInterestIncomeAsync(CancellationToken ct = default);
    
    // === Intercompany Operations ===
    Task<decimal> GetIntercompanyReceivablesAsync(CancellationToken ct = default);
    Task<decimal> GetIntercompanyPayablesAsync(CancellationToken ct = default);
    Task<decimal> GetIntercompanyVolumeAsync(CancellationToken ct = default);
    
    // === Collateral Operations ===
    Task<decimal> GetTotalCollateralValueAsync(CancellationToken ct = default);
    Task<decimal> GetPledgedCollateralAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableCollateralAsync(CancellationToken ct = default);
    
    // === Merkle/Hash Operations ===
    Task<string> ComputeVaultMerkleRootAsync(CancellationToken ct = default);
    Task<string> ComputePaymentMerkleRootAsync(CancellationToken ct = default);
    Task<string> ComputeSettlementMerkleRootAsync(CancellationToken ct = default);
    Task<string> GetVaultMerkleRootAsync(CancellationToken ct = default);
}

// === Summary DTOs ===

public record VaultSummary(
    string VaultId,
    string VaultType,
    string Currency,
    decimal Balance,
    bool IsLocked,
    DateTime CreatedAt
);

public record PaymentSummary(
    string PaymentId,
    string State,
    decimal Amount,
    string Currency,
    DateTime CreatedAt
);

public record CreditLineSummary(
    string CreditLineId,
    string FacilityType,
    decimal Limit,
    decimal Utilized,
    decimal Available,
    string Currency
);

public record NostroSummary(
    string AccountId,
    string BankName,
    string Currency,
    decimal Balance,
    DateTime LastUpdated
);

public record BankProfileSummary(
    string ProfileId,
    string BankName,
    string Country,
    bool IsActive,
    DateTime CreatedAt
);

public record CryptoBalanceSummary(
    string WalletId,
    string Symbol,
    decimal Balance,
    decimal UsdValue,
    DateTime LastUpdated
);

public record CounterpartyExposureSummary(
    string CounterpartyId,
    string CounterpartyName,
    decimal GrossExposure,
    decimal NetExposure,
    decimal Limit
);

public record TenantSummary(
    string TenantId,
    string TenantName,
    bool IsActive,
    bool IsIsolated,
    decimal AllocatedCapital,
    DateTime CreatedAt
);
