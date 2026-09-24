using System;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;

namespace KoreNet.API.Handlers
{
    public interface ITwoPhaseTransactionHandler
    {
        Task<StagedTransactionEntity> PrepareAsync(string vaultId, string type, decimal amount, string currency, string? preparedBy, string? approvalsJson, string? metadataJson, DateTimeOffset? expiresAt, CancellationToken ct = default);
        Task<bool> CommitAsync(Guid id, byte[]? rowVersion, CancellationToken ct = default);
        Task<bool> AbortAsync(Guid id, byte[]? rowVersion, CancellationToken ct = default);
    }

    public class TwoPhaseTransactionHandler : ITwoPhaseTransactionHandler
    {
        private readonly IStagedTransactionRepository _repo;

        public TwoPhaseTransactionHandler(IStagedTransactionRepository repo)
        {
            _repo = repo;
        }

        public Task<StagedTransactionEntity> PrepareAsync(string vaultId, string type, decimal amount, string currency, string? preparedBy, string? approvalsJson, string? metadataJson, DateTimeOffset? expiresAt, CancellationToken ct = default)
        {
            var entity = new StagedTransactionEntity
            {
                Id = Guid.Empty,
                VaultId = vaultId,
                Type = type,
                Amount = amount,
                Currency = currency,
                PreparedBy = preparedBy,
                ApprovalsJson = approvalsJson,
                MetadataJson = metadataJson,
                ExpiresAt = expiresAt
            };
            return _repo.PrepareAsync(entity, ct);
        }

        public Task<bool> CommitAsync(Guid id, byte[]? rowVersion, CancellationToken ct = default)
        {
            return _repo.CommitAsync(id, rowVersion, ct);
        }

        public Task<bool> AbortAsync(Guid id, byte[]? rowVersion, CancellationToken ct = default)
        {
            return _repo.AbortAsync(id, rowVersion, ct);
        }
    }
}
