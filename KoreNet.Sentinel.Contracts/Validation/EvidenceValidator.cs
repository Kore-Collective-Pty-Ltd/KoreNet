using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for EvidenceDto.
/// Enforces evidence requirements for escalation.
/// </summary>
public sealed class EvidenceValidator : AbstractValidator<EvidenceDto>
{
    public EvidenceValidator()
    {
        RuleFor(x => x.AbsenceOfAckProof)
            .NotEmpty()
            .WithMessage("evidence.absence_of_ack_proof is required");

        // Validate attachments if present
        RuleForEach(x => x.Attachments)
            .SetValidator(new AttachmentValidator());

        // Validate lick_signature_hash format if present
        When(x => !string.IsNullOrEmpty(x.LickSignatureHash), () =>
        {
            RuleFor(x => x.LickSignatureHash)
                .Length(64)
                .WithMessage("evidence.lick_signature_hash must be exactly 64 characters if provided")
                .Matches("^[a-fA-F0-9]{64}$")
                .WithMessage("evidence.lick_signature_hash must be a valid SHA256 hex string if provided");
        });
    }
}
