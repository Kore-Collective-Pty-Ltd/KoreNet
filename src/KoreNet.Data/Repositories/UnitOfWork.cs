using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore.Storage;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Repositories
{
    /// <summary>
    /// Unit of Work implementation for coordinating repository operations and transactions.
    /// </summary>
    public class UnitOfWork : IUnitOfWork
    {
        private readonly KoreNetLedgerDbContext _context;
        private IDbContextTransaction? _transaction;
        private bool _disposed;

        private IAppendOnlyRepository<GenesisAnchorEntity>? _genesisAnchors;
        private IRepository<LedgerAccountEntity>? _ledgerAccounts;
        private IRepository<LedgerEntryEntity>? _ledgerEntries;
        private IRepository<AccountBalanceEntity>? _accountBalances;
        private IRepository<LiquidityStateEntity>? _liquidityStates;
        private IAppendOnlyRepository<ForensicEventEntity>? _forensicEvents;
        private IRepository<EvidenceBundleEntity>? _evidenceBundles;

        public UnitOfWork(KoreNetLedgerDbContext context)
        {
            _context = context ?? throw new ArgumentNullException(nameof(context)); // Production: null guard
        }

        public IAppendOnlyRepository<GenesisAnchorEntity> GenesisAnchors =>
            _genesisAnchors ??= new AppendOnlyRepository<GenesisAnchorEntity>(_context);

        public IRepository<LedgerAccountEntity> LedgerAccounts =>
            _ledgerAccounts ??= new Repository<LedgerAccountEntity>(_context);

        public IRepository<LedgerEntryEntity> LedgerEntries =>
            _ledgerEntries ??= new Repository<LedgerEntryEntity>(_context);

        public IRepository<AccountBalanceEntity> AccountBalances =>
            _accountBalances ??= new Repository<AccountBalanceEntity>(_context);

        public IRepository<LiquidityStateEntity> LiquidityStates =>
            _liquidityStates ??= new Repository<LiquidityStateEntity>(_context);

        public IAppendOnlyRepository<ForensicEventEntity> ForensicEvents =>
            _forensicEvents ??= new AppendOnlyRepository<ForensicEventEntity>(_context);

        public IRepository<EvidenceBundleEntity> EvidenceBundles =>
            _evidenceBundles ??= new Repository<EvidenceBundleEntity>(_context);

        public async Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
        {
            return await _context.SaveChangesAsync(cancellationToken);
        }

        public async Task BeginTransactionAsync(CancellationToken cancellationToken = default)
        {
            _transaction = await _context.Database.BeginTransactionAsync(cancellationToken);
        }

        public async Task CommitTransactionAsync(CancellationToken cancellationToken = default)
        {
            if (_transaction != null)
            {
                await _transaction.CommitAsync(cancellationToken);
                await _transaction.DisposeAsync();
                _transaction = null;
            }
        }

        public async Task RollbackTransactionAsync(CancellationToken cancellationToken = default)
        {
            if (_transaction != null)
            {
                await _transaction.RollbackAsync(cancellationToken);
                await _transaction.DisposeAsync();
                _transaction = null;
            }
        }

        public void Dispose()
        {
            Dispose(true);
            GC.SuppressFinalize(this);
        }

        protected virtual void Dispose(bool disposing)
        {
            if (!_disposed && disposing)
            {
                _transaction?.Dispose();
                _context.Dispose();
            }
            _disposed = true;
        }
    }
}
