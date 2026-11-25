using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Finality;

/// <summary>A normalised observation from an external truth source.</summary>
public sealed record TruthObservation
{
    public required string KoreId { get; init; }
    public required string InstitutionId { get; init; }
    public required string SourceSystem { get; init; }
    public required EvidenceClass AuthorityClass { get; init; }
    public required EvidenceObservation ObservedState { get; init; }
    public required DateTimeOffset ObservedAt { get; init; }
    public required string Jurisdiction { get; init; }
    public string? Amount { get; init; }
    public string? Currency { get; init; }
    public string? Accounts { get; init; } // Observed account identifier; not proof of authorized destination.
    public string? ReferenceId { get; init; }   // ledger entry / posting / journal / settlement id
    public string? PayloadHash { get; init; }
    public string? Signature { get; init; }
    public string? SignerIdentity { get; init; }
    public string? CertificateThumbprint { get; init; }
    public string? EvidencePointer { get; init; }
    public string? Uetr { get; init; }
    public string? MandateId { get; init; }
    public string? DelegationId { get; init; }
}

/// <summary>
/// Shared observation → evidence normaliser (spec §38–44). Each adapter fixes the
/// truth dimension; unverified adapter observations are internal corroboration only.
/// External evidence requires a separately authenticated verification path.
/// </summary>
public abstract class TruthAdapterBase
{
    private readonly IFinalityEvidenceGraph _graph;
    private readonly IKsscpEventSink _events;
    private readonly TruthDimension _dimension;

    protected TruthAdapterBase(
        IFinalityEvidenceGraph graph, IKsscpEventSink events, TruthDimension dimension)
    {
        _graph = graph;
        _events = events;
        _dimension = dimension;
    }

    /// <summary>The truth dimension this adapter emits evidence for.</summary>
    public TruthDimension Dimension => _dimension;

    public virtual async Task<FinalityEvidence> SubmitAsync(
        TruthObservation obs, string correlationId, CancellationToken ct = default)
    {
        // This normalization path cannot authenticate institutional authority.
        // Retain only internal corroboration until a trusted verifier is bound.
        if (obs.AuthorityClass != EvidenceClass.H)
            throw new InvalidOperationException("Authenticated institutional evidence verification is required; unverified observations must be internal corroboration.");

        var evidence = new FinalityEvidence
        {
            KoreId = obs.KoreId,
            Uetr = obs.Uetr,
            CorrelationId = correlationId,
            MandateId = obs.MandateId,
            DelegationId = obs.DelegationId,
            InstitutionId = obs.InstitutionId,
            SourceSystem = obs.SourceSystem,
            Dimension = _dimension,
            ObservedState = obs.ObservedState,
            AuthorityClass = obs.AuthorityClass,
            ObservedAt = obs.ObservedAt,
            Amount = obs.Amount,
            Currency = obs.Currency,
            Accounts = obs.Accounts,
            LedgerEntryId = _dimension is TruthDimension.DestinationLedger or TruthDimension.CorePosting ? obs.ReferenceId : null,
            PostingId = _dimension == TruthDimension.CorePosting ? obs.ReferenceId : null,
            JournalId = _dimension == TruthDimension.CorePosting ? obs.ReferenceId : null,
            SettlementId = _dimension == TruthDimension.SettlementAssetMovement ? obs.ReferenceId : null,
            PayloadHash = obs.PayloadHash,
            Signature = obs.Signature,
            SignerIdentity = obs.SignerIdentity,
            CertificateThumbprint = obs.CertificateThumbprint,
            Jurisdiction = obs.Jurisdiction,
            EvidencePointer = obs.EvidencePointer
        };
        return await _graph.AppendAsync(evidence, correlationId, ct);
    }

    protected Task EmitAsync(string eventType, string correlationId, string koreId, CancellationToken ct)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["koreId"] = koreId }
        }, ct).AsTask();
}

/// <summary>§38 — source-of-funds truth: bank balance, vault, ledger, CSD, custody, DLT, reserve, nostro, statement.</summary>
public sealed class SourceFundsProofService : TruthAdapterBase
{
    public SourceFundsProofService(IFinalityEvidenceGraph g, IKsscpEventSink e)
        : base(g, e, TruthDimension.SourceFunds) { }
}

/// <summary>§39 — ledger truth: core ledger API, CDC, journal, statement feeds (MT940/942, camt.052-054, BAI2).</summary>
public sealed class LedgerTruthService : TruthAdapterBase
{
    public LedgerTruthService(IFinalityEvidenceGraph g, IKsscpEventSink e)
        : base(g, e, TruthDimension.CorePosting) { }

    public Task<FinalityEvidence> SubmitLedgerObservationAsync(
        TruthObservation obs, string correlationId, CancellationToken ct = default)
        => SubmitAsync(obs, correlationId, ct);
}

/// <summary>§40 — beneficiary credit truth: beneficiary ledger, statement, open banking, ERP, cash-management.</summary>
public sealed class BeneficiaryCreditProofService : TruthAdapterBase
{
    public BeneficiaryCreditProofService(IFinalityEvidenceGraph g, IKsscpEventSink e)
        : base(g, e, TruthDimension.BeneficiaryCredit) { }
}

/// <summary>§41 — settlement truth: RTGS, central-bank settlement, clearing, CSD, DLT. No KoreNet component may claim central-bank settlement without authorised evidence — external authority must be independently authenticated.</summary>
public sealed class SettlementTruthService : TruthAdapterBase
{
    public SettlementTruthService(IFinalityEvidenceGraph g, IKsscpEventSink e)
        : base(g, e, TruthDimension.SettlementAssetMovement) { }
}

/// <summary>§42 — nostro truth: instruction + internal nostro ledger + correspondent evidence + settlement evidence.</summary>
public sealed class NostroTruthService : TruthAdapterBase
{
    public NostroTruthService(IFinalityEvidenceGraph g, IKsscpEventSink e)
        : base(g, e, TruthDimension.Nostro) { }
}

/// <summary>
/// §43 — suspense truth. A suspense/repair/hold item is recorded as a Contradicted
/// observation on SuspenseClear (blocking finality) plus KRPT.PAYMENT.SUSPENSE_DETECTED.
/// Clearance records a Confirmed observation. Suspense is never beneficiary credit.
/// </summary>
public sealed class SuspenseLedgerService : TruthAdapterBase
{
    public SuspenseLedgerService(IFinalityEvidenceGraph g, IKsscpEventSink e)
        : base(g, e, TruthDimension.SuspenseClear) { }

    public async Task<FinalityEvidence> RecordSuspenseItemAsync(
        TruthObservation obs, string kind, string correlationId, CancellationToken ct = default)
    {
        var evidence = await SubmitAsync(obs with { ObservedState = EvidenceObservation.Contradicted },
            correlationId, ct);
        await EmitAsync(KrptEvents.PaymentSuspenseDetected, correlationId, obs.KoreId, ct);
        return evidence;
    }

    public Task<FinalityEvidence> RecordClearanceAsync(
        TruthObservation obs, string correlationId, CancellationToken ct = default)
        => SubmitAsync(obs with { ObservedState = EvidenceObservation.Confirmed }, correlationId, ct);
}
