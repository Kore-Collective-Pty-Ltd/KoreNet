using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Mandatory pre-execution controls (handoff mandatoryControls). Each control is
/// a validator that either passes or throws a deterministic StpException. None
/// of them may produce a "hold" — pass or deterministic refuse, nothing else.
/// </summary>
public interface IStpControl
{
    string ControlName { get; }
    Task ValidateAsync(CanonicalTransfer transfer, CancellationToken ct);
}

/// <summary>Resolves the beneficial-holder KoreID and verifies the legal beneficiary.</summary>
public interface IBeneficiaryRegistry
{
    /// <summary>Returns the verified beneficiary, or null if unresolvable.</summary>
    Task<LegalBeneficiary?> ResolveVerifiedAsync(string koreId, string beneficiaryId, CancellationToken ct);

    /// <summary>True if the destination is registered as approved for this beneficiary.</summary>
    Task<bool> IsApprovedDestinationAsync(string beneficiaryId, ApprovedDestination destination, CancellationToken ct);
}

/// <summary>Available-funds validation against the funding source.</summary>
public interface IFundsService
{
    Task<decimal> GetAvailableAsync(FundingSource source, string currency, CancellationToken ct);

    /// <summary>Atomically earmark funds for a payment (FUNDED). Idempotent per paymentId.</summary>
    Task<bool> TryEarmarkAsync(string paymentId, FundingSource source, decimal amount, string currency, CancellationToken ct);
}

/// <summary>Sanctions + AML screening. Refuses via COMPLIANCE_EXCEPTION, never holds.</summary>
public interface IComplianceScreener
{
    Task<ComplianceDecision> ScreenAsync(CanonicalTransfer transfer, CancellationToken ct);
}

public sealed record ComplianceDecision(bool Allowed, string? Reason = null)
{
    public static readonly ComplianceDecision Allow = new(true);
    public static ComplianceDecision Refuse(string reason) => new(false, reason);
}

// ─── Bundled control implementations ─────────────────────────────────────────

/// <summary>Schema-level checks on the canonical transfer itself.</summary>
public sealed class CanonicalShapeControl : IStpControl
{
    public string ControlName => "canonical-shape";

    public Task ValidateAsync(CanonicalTransfer t, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(t.PaymentId)) throw StpException.RoutingData(nameof(t.PaymentId));
        if (string.IsNullOrWhiteSpace(t.CorrelationId)) throw StpException.RoutingData(nameof(t.CorrelationId));
        if (string.IsNullOrWhiteSpace(t.IdempotencyKey)) throw StpException.RoutingData(nameof(t.IdempotencyKey));
        if (string.IsNullOrWhiteSpace(t.BeneficialHolderKoreId))
            throw StpException.Beneficiary("beneficialHolderKoreId is required");
        if (t.Amount <= 0m)
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                "amount must be positive", nameof(t.Amount));
        if (string.IsNullOrWhiteSpace(t.Currency) || t.Currency.Length > 12)
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                "currency is required", nameof(t.Currency));
        if (t.Funding.RequiresSourceOfFundsEvidence && string.IsNullOrWhiteSpace(t.SourceOfFundsEvidenceRef))
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                "source-of-funds evidence required for this funding kind", nameof(t.SourceOfFundsEvidenceRef));
        return Task.CompletedTask;
    }
}

/// <summary>Beneficiary validation: resolve KoreID before routing, verify beneficial holder.</summary>
public sealed class BeneficiaryControl : IStpControl
{
    private readonly IBeneficiaryRegistry _registry;
    public BeneficiaryControl(IBeneficiaryRegistry registry) => _registry = registry;
    public string ControlName => "beneficiary-validation";

    public async Task ValidateAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var resolved = await _registry.ResolveVerifiedAsync(
            t.BeneficialHolderKoreId, t.Beneficiary.BeneficiaryId, ct);
        if (resolved is null)
            throw StpException.Beneficiary(
                $"beneficiary '{t.Beneficiary.BeneficiaryId}' could not be resolved/verified for KoreID '{t.BeneficialHolderKoreId}'");
        if (!string.Equals(resolved.LegalName, t.Beneficiary.LegalName, StringComparison.Ordinal))
            throw StpException.Beneficiary("legal beneficiary name does not match registry");
    }
}

/// <summary>Designated-destination validation + approval lock.</summary>
public sealed class DestinationControl : IStpControl
{
    private readonly IBeneficiaryRegistry _registry;
    public DestinationControl(IBeneficiaryRegistry registry) => _registry = registry;
    public string ControlName => "designated-destination-validation";

    public async Task ValidateAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var d = t.Destination;
        if (string.IsNullOrWhiteSpace(d.Address))
            throw StpException.Destination("destination address is required");
        if (!d.IsApproved)
            throw StpException.Destination("destination is not pre-approved for the beneficiary");
        if (d.Kind == ApprovedDestination.Kinds.BankAccount &&
            (d.BankIdentifiers.Count == 0 || string.IsNullOrWhiteSpace(d.BankIdentifiers.GetValueOrDefault("bic"))))
            throw StpException.Destination("bank account destination requires a BIC");
        if (d.Kind == ApprovedDestination.Kinds.DltWallet &&
            (string.IsNullOrWhiteSpace(d.DltNetwork) || string.IsNullOrWhiteSpace(d.DltAsset)))
            throw StpException.Destination("DLT wallet destination requires network and asset");
        if (!await _registry.IsApprovedDestinationAsync(t.Beneficiary.BeneficiaryId, d, ct))
            throw StpException.Destination("destination not on the beneficiary's approved-destination list");
    }
}

/// <summary>Available-funds validation.</summary>
public sealed class FundsControl : IStpControl
{
    private readonly IFundsService _funds;
    public FundsControl(IFundsService funds) => _funds = funds;
    public string ControlName => "available-funds-validation";

    public async Task ValidateAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var available = await _funds.GetAvailableAsync(t.Funding, t.Currency, ct);
        if (available < t.Amount)
            throw StpException.InsufficientFunds(t.Funding.SourceAccountId, t.Amount, available);
    }
}

/// <summary>Sanctions + AML screening — refuse deterministically, never hold.</summary>
public sealed class ComplianceControl : IStpControl
{
    private readonly IComplianceScreener _screener;
    public ComplianceControl(IComplianceScreener screener) => _screener = screener;
    public string ControlName => "sanctions-aml";

    public async Task ValidateAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var decision = await _screener.ScreenAsync(t, ct);
        if (!decision.Allowed)
            throw StpException.Compliance(decision.Reason ?? "sanctions/AML refusal");
    }
}
