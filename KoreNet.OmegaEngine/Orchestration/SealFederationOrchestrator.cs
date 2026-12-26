using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using KoreNet.OmegaEngine.Harmonic;

namespace KoreNet.OmegaEngine.Orchestration;

/// <summary>
/// Transaction→federation orchestration: takes a transaction's evidence,
/// produces a harmonic seal, anchors the commitment, and federates the sealed
/// evidence to every registered federation peer. Federation is honest in
/// verdict: FEDERATED only when every peer acknowledged; PARTIAL names the
/// failing peers; an unanchored seal carries a null anchor hash and must not
/// be presented as anchored.
/// </summary>
public sealed class SealFederationOrchestrator
{
    /// <summary>A federation peer that accepts sealed evidence.</summary>
    public interface IFederationPeer
    {
        string PeerId { get; }
        Task<bool> ReceiveAsync(HarmonicSeal seal, string? anchorTxHash, CancellationToken ct);
    }

    public enum FederationOutcome { Federated, Partial, Failed }

    public sealed record FederationReceipt(
        string TransactionId,
        string SealId,
        FederationOutcome Outcome,
        IReadOnlyList<string> AcknowledgedPeers,
        IReadOnlyList<string> FailedPeers,
        string? AnchorTxHash,
        long? AnchorBlockNumber);

    private readonly HarmonicSealService _seals;
    private readonly IChainAnchorSubmitter _anchor;
    private readonly IReadOnlyList<IFederationPeer> _peers;

    public SealFederationOrchestrator(
        HarmonicSealService seals,
        IChainAnchorSubmitter anchor,
        IEnumerable<IFederationPeer> peers)
    {
        _seals = seals;
        _anchor = anchor;
        _peers = peers.ToList();
    }

    public async Task<FederationReceipt> OrchestrateAsync(
        string transactionId,
        IReadOnlyList<string> evidence,
        IReadOnlyList<string> ledgerEntries,
        IReadOnlyList<string> signatures,
        string scope,
        string policyCommitment,
        string authorityCommitment,
        DateTimeOffset timestamp,
        string? previousSealId = null,
        CancellationToken ct = default)
    {
        var seal = _seals.Create(
            SealTier.H1_Evidence,
            evidence: evidence.Concat(new[] { $"transaction:{transactionId}" }),
            ledgerEntries: ledgerEntries,
            dependencies: Array.Empty<string>(),
            policyCommitment: policyCommitment,
            authorityCommitment: authorityCommitment,
            signatures: signatures,
            scope: scope,
            limitations: Array.Empty<string>(),
            previousSealId: previousSealId,
            timestamp: timestamp);

        var anchor = await _anchor.SubmitAnchorAsync(seal.Commitment, transactionId, ct);

        var acked = new List<string>();
        var failed = new List<string>();
        foreach (var peer in _peers)
        {
            bool ok;
            try
            {
                ok = await peer.ReceiveAsync(seal, anchor?.TxHash, ct);
            }
            catch (OperationCanceledException) { throw; }
            catch
            {
                ok = false;
            }
            (ok ? acked : failed).Add(peer.PeerId);
        }

        var outcome = failed.Count == 0 && acked.Count > 0
            ? FederationOutcome.Federated
            : acked.Count > 0
                ? FederationOutcome.Partial
                : FederationOutcome.Failed;

        return new FederationReceipt(
            transactionId, seal.SealId, outcome, acked, failed,
            anchor?.TxHash, anchor?.BlockNumber);
    }
}
