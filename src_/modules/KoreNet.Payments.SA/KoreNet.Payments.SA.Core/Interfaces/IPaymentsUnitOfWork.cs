namespace KoreNet.Payments.SA.Core.Interfaces;

public interface IPaymentsUnitOfWork : IDisposable
{
    ITransactionRepository Transactions { get; }
    IClearingConfirmationRepository ClearingConfirmations { get; }
    IComplianceEventRepository ComplianceEvents { get; }
    IVisibilityStateLogRepository VisibilityStateLogs { get; }
    Task<int> SaveChangesAsync(CancellationToken ct = default);
    Task BeginTransactionAsync(CancellationToken ct = default);
    Task CommitTransactionAsync(CancellationToken ct = default);
    Task RollbackTransactionAsync(CancellationToken ct = default);
}
