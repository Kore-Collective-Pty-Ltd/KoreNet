using System.Text.Json;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Bank-side GL/account posting seam — the surface that extends settlement
/// past the connector ledger onto the bank's own books.
///
/// PostPresettlementAsync posts the presettlement entries (infinity/nostro
/// facility debit, settlement-in-transit credit) BEFORE the payment is
/// dispatched and before any bank ack is awaited. PostBankCreditAsync posts
/// the final credit (settlement-in-transit debit, beneficiary account/GL
/// credit) after a verified bank-issued ack. ReleasePresettlementAsync unwinds
/// the presettlement when the payment terminates without settling.
///
/// Implementations MUST fail closed: a posting that cannot produce upstream
/// evidence throws — a presettlement is never claimed without a receipt.
/// </summary>
public interface IBankSidePoster
{
    /// <summary>Post the presettlement GL/account entries. Idempotent per paymentId.</summary>
    Task<BankSidePostingReceipt> PostPresettlementAsync(CanonicalTransfer transfer, CancellationToken ct);

    /// <summary>Post the final bank-side credit after verified bank ack. Idempotent per paymentId.</summary>
    Task<BankSidePostingReceipt> PostBankCreditAsync(CanonicalTransfer transfer, BankAckEvidence ack, CancellationToken ct);

    /// <summary>Release/unwind the presettlement on terminal failure. Best-effort, never throws.</summary>
    Task ReleasePresettlementAsync(CanonicalTransfer transfer, CancellationToken ct);
}

/// <summary>
/// Bank-issued acknowledgement evidence source. The ack gate only promotes a
/// payment to FINAL on evidence that is bank-issued, carries a reference, and
/// matches the transfer on paymentId + amount + currency + beneficiary +
/// destination.
/// </summary>
public interface IBankAckSource
{
    /// <summary>Verified bank ack matching this transfer, or null.</summary>
    Task<BankAckEvidence?> GetVerifiedAckAsync(CanonicalTransfer transfer, CancellationToken ct);

    /// <summary>
    /// Ingest bank-issued ack evidence (pain.002 / camt.054 / MT910 / bank
    /// callback). Verifies bank-issued + reference presence, then persists.
    /// Field matching against the transfer is enforced at the gate.
    /// </summary>
    Task<BankAckEvidence> RecordAckAsync(BankAckEvidence ack, CancellationToken ct);
}

/// <summary>
/// Sovereign settlement orchestration — Eternal Dragon Kingdom and Emperor
/// Satoshi are assigned to orchestrate every payment's settlement. The
/// manifest is recorded on the settlement record; delivery mode states
/// honestly how the assignment reached the agents.
/// </summary>
public interface ISettlementOrchestratorAgents
{
    Task<SettlementOrchestrationManifest> AssignAsync(CanonicalTransfer transfer, CancellationToken ct);
}

// ─── Reference implementations (tests / non-fleet hosts) ────────────────────

/// <summary>
/// Reference bank-side poster: records postings in memory and returns honest
/// receipts. Production binds FleetBankSidePoster — the bank GL/account seam
/// with DLT failover.
/// </summary>
public class InMemoryBankSidePoster : IBankSidePoster
{
    private readonly object _lock = new();
    private readonly Dictionary<string, BankSidePostingReceipt> _presettlements = new(StringComparer.Ordinal);
    private readonly Dictionary<string, BankSidePostingReceipt> _credits = new(StringComparer.Ordinal);
    private readonly HashSet<string> _released = new(StringComparer.Ordinal);

    public IReadOnlyDictionary<string, BankSidePostingReceipt> Presettlements
    { get { lock (_lock) return new Dictionary<string, BankSidePostingReceipt>(_presettlements); } }
    public IReadOnlyDictionary<string, BankSidePostingReceipt> Credits
    { get { lock (_lock) return new Dictionary<string, BankSidePostingReceipt>(_credits); } }
    public IReadOnlyCollection<string> Released
    { get { lock (_lock) return _released.ToList(); } }

    public Task<BankSidePostingReceipt> PostPresettlementAsync(CanonicalTransfer t, CancellationToken ct)
    {
        lock (_lock)
        {
            if (_presettlements.TryGetValue(t.PaymentId, out var existing))
                return Task.FromResult(existing); // idempotent
            var receipt = new BankSidePostingReceipt
            {
                PostingId = $"PRESERT-{t.PaymentId}",
                Kind = StpOpKinds.Presettlement,
                Channel = "BANK_GL",
                Reference = $"GL-PRE-{t.PaymentId}"
            };
            _presettlements[t.PaymentId] = receipt;
            return Task.FromResult(receipt);
        }
    }

    public Task<BankSidePostingReceipt> PostBankCreditAsync(CanonicalTransfer t, BankAckEvidence ack, CancellationToken ct)
    {
        lock (_lock)
        {
            if (_credits.TryGetValue(t.PaymentId, out var existing))
                return Task.FromResult(existing);
            var receipt = new BankSidePostingReceipt
            {
                PostingId = $"CREDIT-{t.PaymentId}",
                Kind = StpOpKinds.BankCredit,
                Channel = "BANK_GL",
                Reference = $"GL-CR-{ack.BankReference}"
            };
            _credits[t.PaymentId] = receipt;
            return Task.FromResult(receipt);
        }
    }

    public Task ReleasePresettlementAsync(CanonicalTransfer t, CancellationToken ct)
    {
        lock (_lock) _released.Add(t.PaymentId);
        return Task.CompletedTask;
    }
}

/// <summary>
/// Store-backed bank ack source: ack evidence is persisted on the settlement
/// record (durable across restarts) and re-verified against the transfer on
/// every read — a stored ack that no longer matches can never promote FINAL.
/// </summary>
public class StoreBankAckSource : IBankAckSource
{
    private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };

    private readonly IStpStore _store;

    public StoreBankAckSource(IStpStore store) => _store = store;

    public virtual async Task<BankAckEvidence?> GetVerifiedAckAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        var json = await _store.GetSettlementOpAsync(transfer.PaymentId, StpOpKinds.BankAck, ct);
        if (string.IsNullOrWhiteSpace(json)) return null;
        BankAckEvidence? ack;
        try { ack = JsonSerializer.Deserialize<BankAckEvidence>(json, JsonOpts); }
        catch (JsonException) { return null; }
        return ack is not null && ack.MatchesTransfer(transfer) ? ack : null;
    }

    public virtual async Task<BankAckEvidence> RecordAckAsync(BankAckEvidence ack, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(ack.PaymentId) || string.IsNullOrWhiteSpace(ack.BankReference)
            || string.IsNullOrWhiteSpace(ack.Channel))
            throw StpException.RoutingData("bank ack requires paymentId, bankReference and channel");
        if (!ack.BankIssued || string.IsNullOrWhiteSpace(ack.EvidenceHash))
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                "bank ack evidence must be bank-issued and carry an evidence reference — self-asserted acks are refused",
                nameof(BankAckEvidence.BankIssued));

        var verified = ack with { Verified = true };
        await _store.RecordSettlementOpAsync(
            verified.PaymentId, StpOpKinds.BankAck,
            JsonSerializer.Serialize(verified, JsonOpts), ct);
        return verified;
    }
}

/// <summary>
/// Reference orchestrator-agent assignment: records the sovereign manifest
/// (Eternal Dragon Kingdom + Emperor Satoshi) for every payment. Delivery is
/// RECORDED — the durable manifest is the evidence; fleet hosts deliver via
/// the event bus / agent bus on top of the same manifest.
/// </summary>
public class ManifestSettlementOrchestratorAgents : ISettlementOrchestratorAgents
{
    public Task<SettlementOrchestrationManifest> AssignAsync(CanonicalTransfer transfer, CancellationToken ct) =>
        Task.FromResult(new SettlementOrchestrationManifest
        {
            PaymentId = transfer.PaymentId,
            CorrelationId = transfer.CorrelationId,
            DeliveryMode = "RECORDED"
        });
}
