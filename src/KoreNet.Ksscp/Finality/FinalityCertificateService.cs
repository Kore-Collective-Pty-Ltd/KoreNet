using System.Security.Cryptography;
using System.Text;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Finality;

/// <summary>
/// Spec §47 — issues FinalityCertificates. Fails closed unless the consensus engine
/// finds IRREVOCABLY_FINAL. The Trust Anchor attests the integrity of the evidence
/// framework — never the underlying financial fact.
/// </summary>
public interface IFinalityCertificateService
{
    Task<FinalityCertificate> IssueAsync(
        string koreId, string amount, string currency, string jurisdiction, string rail,
        string? originator = null, string? beneficiary = null,
        string policyVersion = "1.0.0", string engineVersion = "ksscp-finality/1.0.0",
        CancellationToken ct = default);
}

public sealed class FinalityCertificateService : IFinalityCertificateService
{
    private readonly IFinalityEvidenceGraph _graph;
    private readonly IFinalityConsensusEngine _consensus;
    private readonly IKsscpEventSink _events;

    public FinalityCertificateService(
        IFinalityEvidenceGraph graph,
        IFinalityConsensusEngine consensus,
        IKsscpEventSink events)
    {
        _graph = graph;
        _consensus = consensus;
        _events = events;
    }

    public async Task<FinalityCertificate> IssueAsync(
        string koreId, string amount, string currency, string jurisdiction, string rail,
        string? originator = null, string? beneficiary = null,
        string policyVersion = "1.0.0", string engineVersion = "ksscp-finality/1.0.0",
        CancellationToken ct = default)
    {
        var verdict = await _consensus.EvaluateAsync(koreId, ct);
        if (verdict.EligibleState != OmegaFinalityState.IrrevocablyFinal)
            throw new InvalidOperationException(
                $"Finality certificate refused for {koreId}: evidence supports only {verdict.EligibleState} " +
                $"(missing: {string.Join(", ", verdict.MissingDimensions)}; contradictions: {verdict.Contradictions.Count})");

        var chain = await _graph.GetChainAsync(koreId, ct);
        if (!await _graph.VerifyChainAsync(koreId, ct))
            throw new InvalidOperationException($"Evidence chain for {koreId} fails integrity verification");

        string Proof(TruthDimension d) => chain
            .Where(e => e.Dimension == d && e.ObservedState == EvidenceObservation.Confirmed && e.IsExternal)
            .Select(e => e.EvidenceHash)
            .FirstOrDefault(h => !string.IsNullOrWhiteSpace(h))
            ?? throw new InvalidOperationException($"Missing external evidence hash for {d}; certificate refused.");

        var hashes = chain.Select(e => e.EvidenceHash ?? "").Where(h => h.Length > 0).ToArray();
        var cert = new FinalityCertificate
        {
            KoreNationTrustAnchorId = "KORENATION-TRUST-ANCHOR-1",
            KsscpPolicyVersion = policyVersion,
            KoreId = koreId,
            Uetr = chain.Select(e => e.Uetr).FirstOrDefault(u => u is not null),
            MandateId = chain.Select(e => e.MandateId).FirstOrDefault(m => m is not null),
            DelegationId = chain.Select(e => e.DelegationId).FirstOrDefault(d => d is not null),
            Amount = amount,
            Currency = currency,
            Originator = originator,
            Beneficiary = beneficiary,
            SourceDebitProof = Proof(TruthDimension.Debit),
            DestinationPostingProof = Proof(TruthDimension.CorePosting),
            BeneficiaryCreditProof = Proof(TruthDimension.BeneficiaryCredit),
            SettlementProof = Proof(TruthDimension.SettlementAssetMovement),
            NostroProof = Proof(TruthDimension.Nostro),
            StatementProof = Proof(TruthDimension.Reconciliation),
            ReconciliationProof = Proof(TruthDimension.Reconciliation),
            EvidenceHashes = hashes,
            MerkleRoot = MerkleRoot(hashes),
            Timestamps = chain.Select(e => e.ObservedAt.ToString("O")).ToArray(),
            Signatures = chain.Select(e => e.Signature ?? "").Where(s => s.Length > 0).ToArray(),
            Jurisdiction = jurisdiction,
            Rail = rail,
            FinalityPolicyVersion = policyVersion,
            EngineVersion = engineVersion
        };

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.TruthFinalityCertificateIssued,
            CorrelationId = koreId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["koreId"] = koreId,
                ["merkleRoot"] = cert.MerkleRoot,
                ["evidenceCount"] = hashes.Length.ToString()
            }
        }, ct);

        return cert;
    }

    /// <summary>Binary Merkle root over evidence hashes (SHA-256, pairwise).</summary>
    public static string MerkleRoot(IReadOnlyList<string> leafHashes)
    {
        if (leafHashes.Count == 0) return "";
        var level = leafHashes.ToArray();
        while (level.Length > 1)
        {
            var next = new string[(level.Length + 1) / 2];
            for (var i = 0; i < level.Length; i += 2)
            {
                var left = level[i];
                var right = i + 1 < level.Length ? level[i + 1] : left;
                next[i / 2] = Convert.ToHexString(
                    SHA256.HashData(Encoding.UTF8.GetBytes(left + right)));
            }
            level = next;
        }
        return level[0];
    }
}
