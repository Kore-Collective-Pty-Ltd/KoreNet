using System.Security.Claims;
using KoreNet.OmegaEngine.Omega777;

namespace KoreNet.API.Services.Omega777;

/// <summary>Who is instructing: the authenticated institution and the verified signer identities.</summary>
public interface IOutboundInstructionContext
{
    string? AuthenticatedInstitutionId { get; }
    IReadOnlyList<string> VerifiedSigners { get; }
}

/// <summary>
/// Resolves the instructing context from the authenticated principal only.
/// The institution comes from the <c>korenet_institution_id</c> claim; the
/// only verified signer is the authenticated subject itself. Nothing is read
/// from the request body and no co-signer or institution is ever inferred —
/// mandates requiring more signers stay blocked until a verified co-signature
/// path supplies them.
/// </summary>
public sealed class HttpOutboundInstructionContext(IHttpContextAccessor accessor) : IOutboundInstructionContext
{
    public const string InstitutionClaim = "korenet_institution_id";

    private ClaimsPrincipal? User =>
        accessor.HttpContext?.User is { Identity.IsAuthenticated: true } user ? user : null;

    public string? AuthenticatedInstitutionId => User?.FindFirst(InstitutionClaim)?.Value;

    public IReadOnlyList<string> VerifiedSigners
    {
        get
        {
            var subject = User?.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User?.FindFirst("sub")?.Value;
            return string.IsNullOrWhiteSpace(subject) ? [] : [subject];
        }
    }
}

/// <summary>
/// The Omega777 final outbound execution boundary for the bank H2H/ISO 20022
/// connectors. Each connector hands its existing transport call to
/// <see cref="DispatchAsync"/>; the call happens only after the journal has
/// persisted the instruction identity and dispatch intent and the gate has
/// authorised it (OmegaSupreme route scope, OmegaAssurance route conditions,
/// OmegaSovereign mandate).
/// </summary>
public sealed class Omega777BankBoundary(RecoverableInstructionDispatcher dispatcher, IOutboundInstructionContext context)
{
    public const string Rail = "iso20022";
    public const string FnbRoute = "fnb-iso20022-crossborder";
    public const string CapitecRoute = "capitec-h2h";
    public const string StandardBankRoute = "standardbank-h2h";

    public OutboundInstruction Build(
        string routeId, string uetr, string? correlationId, decimal? amount, string? currency,
        string? beneficiaryAccount, ExecutionPath path) =>
        new(
            InstructionId: uetr,
            CorrelationId: string.IsNullOrWhiteSpace(correlationId) ? uetr : correlationId,
            AuthenticatedInstitutionId: context.AuthenticatedInstitutionId,
            RouteId: routeId,
            Rail: Rail,
            Currency: currency ?? string.Empty,
            Amount: amount ?? 0m,
            BeneficiaryAccount: beneficiaryAccount ?? string.Empty,
            VerifiedSigners: context.VerifiedSigners,
            Path: path,
            Uetr: uetr);

    public Task<DispatchResult> DispatchAsync(
        OutboundInstruction instruction,
        Func<CancellationToken, Task<BankTransmissionResult>> transmit,
        CancellationToken ct) =>
        dispatcher.DispatchAsync(instruction, new DelegateBankTransport((_, _, token) => transmit(token)), ct);

    /// <summary>Text returned to callers for any outcome that did not transmit.</summary>
    public static string Describe(DispatchResult result) => result.Outcome switch
    {
        DispatchOutcome.Blocked => $"Omega777 blocked transmission: {result.FailedControl!.Control}: {result.FailedControl.Reason}",
        DispatchOutcome.IdentityConflict => "Omega777 blocked transmission: instruction id already journalled with different content",
        DispatchOutcome.PendingReconciliation => "bank outcome unknown; instruction held pending reconciliation (not resent)",
        DispatchOutcome.AlreadyHandled => $"instruction already {result.Entry.State}; not retransmitted",
        _ => result.Entry.Note ?? result.Outcome.ToString(),
    };

    /// <summary>
    /// True when this call may release the funds reservation: the gate refused
    /// it or the bank definitively rejected it. Ambiguous, duplicate and
    /// identity-conflict outcomes keep the reservation — the funds may already
    /// be at the bank, or the reservation belongs to the original attempt.
    /// </summary>
    public static bool MayReleaseReservation(DispatchResult result) =>
        result.Outcome is DispatchOutcome.Blocked or DispatchOutcome.Rejected;
}
