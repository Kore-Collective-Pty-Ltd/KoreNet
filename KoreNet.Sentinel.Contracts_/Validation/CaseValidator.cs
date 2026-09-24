using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for CaseDto.
/// Enforces all case field requirements.
/// </summary>
public sealed class CaseValidator : AbstractValidator<CaseDto>
{
    public CaseValidator()
    {
        RuleFor(x => x.KoreId)
            .NotEmpty()
            .WithMessage("case.kore_id is required");

        RuleFor(x => x.CorrelationId)
            .NotEmpty()
            .WithMessage("case.correlation_id is required");

        RuleFor(x => x.Bank)
            .NotEmpty()
            .WithMessage("case.bank is required");

        RuleFor(x => x.Channel)
            .NotEmpty()
            .WithMessage("case.channel is required");

        RuleFor(x => x.Amount)
            .GreaterThanOrEqualTo(0)
            .WithMessage("case.amount must be non-negative");

        RuleFor(x => x.Currency)
            .NotEmpty()
            .WithMessage("case.currency is required")
            .Length(3)
            .WithMessage("case.currency must be exactly 3 characters (ISO 4217)");

        RuleFor(x => x.ValueDate)
            .NotEmpty()
            .WithMessage("case.value_date is required");

        RuleFor(x => x.PostedAtUtc)
            .NotEmpty()
            .WithMessage("case.posted_at_utc is required");

        RuleFor(x => x.LedgerHashSha256)
            .NotEmpty()
            .WithMessage("case.ledger_hash_sha256 is required")
            .Length(64)
            .WithMessage("case.ledger_hash_sha256 must be exactly 64 hex characters")
            .Matches("^[a-fA-F0-9]{64}$")
            .WithMessage("case.ledger_hash_sha256 must be a valid SHA256 hex string");

        RuleFor(x => x.AckStatus)
            .IsInEnum()
            .WithMessage("case.ack_status must be a valid AckStatus");

        RuleFor(x => x.CurrentTier)
            .InclusiveBetween(0, 5)
            .WithMessage("case.current_tier must be between 0 and 5");

        RuleFor(x => x.CurrentState)
            .IsInEnum()
            .WithMessage("case.current_state must be a valid SentinelState");
    }
}
