using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Repositories
{
    /// <summary>
    /// Unit of Work interface for coordinating repository operations and transactions.
    /// </summary>
    public interface IUnitOfWork : IDisposable
    {
        /// <summary>
        /// Genesis anchors repository (append-only).
        /// </summary>
        IAppendOnlyRepository<GenesisAnchorEntity> GenesisAnchors { get; }

        /// <summary>
        /// Ledger accounts repository.
        /// </summary>
        IRepository<LedgerAccountEntity> LedgerAccounts { get; }

        /// <summary>
        /// Ledger entries repository.
        /// </summary>
        IRepository<LedgerEntryEntity> LedgerEntries { get; }

        /// <summary>
        /// Account balances repository.
        /// </summary>
        IRepository<AccountBalanceEntity> AccountBalances { get; }

        /// <summary>
        /// Liquidity states repository.
        /// </summary>
        IRepository<LiquidityStateEntity> LiquidityStates { get; }

        /// <summary>
        /// Forensic events repository (append-only).
        /// </summary>
        IAppendOnlyRepository<ForensicEventEntity> ForensicEvents { get; }

        /// <summary>
        /// Evidence bundles repository.
        /// </summary>
        IRepository<EvidenceBundleEntity> EvidenceBundles { get; }

        /// <summary>
        /// Saves all changes made in this unit of work to the database.
        /// </summary>
        Task<int> SaveChangesAsync(CancellationToken cancellationToken = default);

        /// <summary>
        /// Begins a new database transaction.
        /// </summary>
        Task BeginTransactionAsync(CancellationToken cancellationToken = default);

        /// <summary>
        /// Commits the current transaction.
        /// </summary>
        Task CommitTransactionAsync(CancellationToken cancellationToken = default);

        /// <summary>
        /// Rolls back the current transaction.
        /// </summary>
        Task RollbackTransactionAsync(CancellationToken cancellationToken = default);
    }
}
