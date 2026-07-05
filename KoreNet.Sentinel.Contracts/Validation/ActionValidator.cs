using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for ActionDto.
/// Enforces action field requirements.
/// </summary>
public sealed class ActionValidator : AbstractValidator<ActionDto>
{
    public ActionValidator()
    {
        RuleFor(x => x.Type)
            .IsInEnum()
            .WithMessage("action.type must be a valid TierActionType");

        RuleFor(x => x.Reason)
            .NotEmpty()
            .WithMessage("action.reason is required");

        // target_tier is required for ENTER_TIER
        When(x => x.Type == TierActionType.ENTER_TIER, () =>
        {
            RuleFor(x => x.TargetTier)
                .NotNull()
                .WithMessage("action.target_tier is required for ENTER_TIER action")
                .InclusiveBetween(0, 5)
                .WithMessage("action.target_tier must be between 0 and 5");
        });

        // Validate evidence if present
        When(x => x.Evidence != null, () =>
        {
            RuleFor(x => x.Evidence!)
                .SetValidator(new EvidenceValidator());
        });
    }
}
