// Migrated from KoreNet.JPM.Totality/kore-jpm-ledger-oracle/Data/LedgerDbContext.cs
// into the shared Fabric store. The four EF entities were declared inside the
// module's LedgerDbContext file under KoreNet.JPM.LedgerOracle.Data; they are
// renamed with the Jpm prefix + Entity suffix to avoid collisions with
// KoreNet.Ledger.Core.Domain.LedgerEntry (also converged on this context) and
// the module's own DTO models in KoreNet.JPM.LedgerOracle.Models.
//
//   LedgerEntry          -> JpmLedgerEntryEntity
//   APOState             -> JpmAPOStateEntity
//   ReconciliationRecord -> JpmReconciliationRecordEntity
//   BalanceSnapshot      -> JpmBalanceSnapshotEntity
#nullable enable

using System;

namespace Fabric.Data.Data.Models;

/// <summary>
/// JPM ledger-oracle journal line (was <c>KoreNet.JPM.LedgerOracle.Data.LedgerEntry</c>).
/// </summary>
public class JpmLedgerEntryEntity
{
    public string EntryId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal DebitAmount { get; set; }
    public decimal CreditAmount { get; set; }
    public string EntryType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
}

/// <summary>
/// APO (Available-to-Promise/Post) state record (was <c>KoreNet.JPM.LedgerOracle.Data.APOState</c>).
/// </summary>
public class JpmAPOStateEntity
{
    public string StateId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public string CurrentState { get; set; } = string.Empty; // VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE
    public string PreviousState { get; set; } = string.Empty;
    public DateTime StateChangedAt { get; set; }
    public string Reason { get; set; } = string.Empty;
}

/// <summary>
/// Ledger/bank reconciliation record (was <c>KoreNet.JPM.LedgerOracle.Data.ReconciliationRecord</c>).
/// </summary>
public class JpmReconciliationRecordEntity
{
    public string RecordId { get; set; } = string.Empty;
    public DateTime ReconciliationDate { get; set; }
    public string AccountId { get; set; } = string.Empty;
    public decimal ExpectedBalance { get; set; }
    public decimal ActualBalance { get; set; }
    public decimal Variance { get; set; }
    public string Status { get; set; } = string.Empty;
    public string Notes { get; set; } = string.Empty;
}

/// <summary>
/// Point-in-time account balance snapshot (was <c>KoreNet.JPM.LedgerOracle.Data.BalanceSnapshot</c>).
/// </summary>
public class JpmBalanceSnapshotEntity
{
    public string SnapshotId { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public DateTime SnapshotDate { get; set; }
    public string Currency { get; set; } = string.Empty;
    public decimal TotalBalance { get; set; }
    public decimal AvailableBalance { get; set; }
    public decimal PendingBalance { get; set; }
    public decimal HeldBalance { get; set; }
}
