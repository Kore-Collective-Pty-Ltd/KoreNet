using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.EntityFrameworkCore.Storage;

namespace KoreNet.Payments.SA.Infrastructure.Persistence.Repositories;

public sealed class PaymentsUnitOfWork : IPaymentsUnitOfWork
{
    private readonly PaymentsSADbContext _context;
    private IDbContextTransaction? _transaction;
    private bool _disposed;

    private ITransactionRepository? _transactions;
    private IClearingConfirmationRepository? _clearingConfirmations;
    private IComplianceEventRepository? _complianceEvents;
    private IVisibilityStateLogRepository? _visibilityStateLogs;

    public PaymentsUnitOfWork(PaymentsSADbContext context)
    {
        _context = context;
    }

    public ITransactionRepository Transactions =>
        _transactions ??= new TransactionRepository(_context);

    public IClearingConfirmationRepository ClearingConfirmations =>
        _clearingConfirmations ??= new ClearingConfirmationRepository(_context);

    public IComplianceEventRepository ComplianceEvents =>
        _complianceEvents ??= new ComplianceEventRepository(_context);

    public IVisibilityStateLogRepository VisibilityStateLogs =>
        _visibilityStateLogs ??= new VisibilityStateLogRepository(_context);

    public async Task<int> SaveChangesAsync(CancellationToken ct = default)
    {
        return await _context.SaveChangesAsync(ct);
    }

    public async Task BeginTransactionAsync(CancellationToken ct = default)
    {
        _transaction = await _context.Database.BeginTransactionAsync(ct);
    }

    public async Task CommitTransactionAsync(CancellationToken ct = default)
    {
        if (_transaction is not null)
        {
            await _transaction.CommitAsync(ct);
            await _transaction.DisposeAsync();
            _transaction = null;
        }
    }

    public async Task RollbackTransactionAsync(CancellationToken ct = default)
    {
        if (_transaction is not null)
        {
            await _transaction.RollbackAsync(ct);
            await _transaction.DisposeAsync();
            _transaction = null;
        }
    }

    public void Dispose()
    {
        if (!_disposed)
        {
            _transaction?.Dispose();
            _context.Dispose();
            _disposed = true;
        }
    }
}
