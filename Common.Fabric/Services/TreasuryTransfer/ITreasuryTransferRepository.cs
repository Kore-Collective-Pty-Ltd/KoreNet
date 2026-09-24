using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// Repository interface for treasury transfer persistence.
    /// </summary>
    public interface ITreasuryTransferRepository
    {
        Task SaveInstructionAsync(TreasuryTransferInstruction instruction, CancellationToken ct = default);
        Task UpdateInstructionAsync(TreasuryTransferInstruction instruction, CancellationToken ct = default);
        Task<TreasuryTransferInstruction?> GetInstructionAsync(string transferId, CancellationToken ct = default);
        Task<TreasuryTransferInstruction?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default);
        Task<List<TreasuryTransferEvent>> GetEventsAsync(string transferId, CancellationToken ct = default);
        Task SaveEventAsync(TreasuryTransferEvent evt, CancellationToken ct = default);
        Task SaveAuditArtifactAsync(TreasuryTransferAuditArtifact artifact, CancellationToken ct = default);
        Task<List<TreasuryTransferAuditArtifact>> GetAuditArtifactsAsync(string transferId, CancellationToken ct = default);
    }

    /// <summary>
    /// Factory interface for creating bank treasury connectors.
    /// </summary>
    public interface IBankTreasuryConnectorFactory
    {
        IBankTreasuryConnector GetConnector(string bankName);
        void RegisterConnector(string bankName, IBankTreasuryConnector connector);
    }
}
