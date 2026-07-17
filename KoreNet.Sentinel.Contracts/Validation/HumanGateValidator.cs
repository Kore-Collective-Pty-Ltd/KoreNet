using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for HumanGateDto.
/// Enforces human gate configuration requirements.
/// </summary>
public sealed class HumanGateValidator : AbstractValidator<HumanGateDto>
{
    private const string BRYAN_EMAIL = "bryan@korenet.cloud";

    public HumanGateValidator()
    {
        RuleFor(x => x.Mode)
            .Equal("SINGLE_STEP")
            .WithMessage("human_gate.mode must be SINGLE_STEP");

        RuleFor(x => x.AllowedActors)
            .NotEmpty()
            .WithMessage("human_gate.allowed_actors must not be empty");

        RuleFor(x => x.Ack)
            .NotNull()
            .WithMessage("human_gate.ack is required");

        // When human gate is required, validate ack
        When(x => x.Required, () =>
        {
            RuleFor(x => x.Ack.Present)
                .Equal(true)
                .WithMessage("human_gate.ack.present must be true when human_gate.required is true");

            RuleFor(x => x.Ack.Actor)
                .NotEmpty()
                .WithMessage("human_gate.ack.actor is required when human_gate.required is true")
                .Equal(BRYAN_EMAIL)
                .WithMessage($"human_gate.ack.actor must be {BRYAN_EMAIL}");

            RuleFor(x => x.Ack.AckTimestampUtc)
                .NotNull()
                .WithMessage("human_gate.ack.ack_timestamp_utc is required when human_gate.required is true");
        });
    }
}

/// <summary>
/// FluentValidation validator for HumanGateAckDto.
/// </summary>
public sealed class HumanGateAckValidator : AbstractValidator<HumanGateAckDto>
{
    private const string BRYAN_EMAIL = "bryan@korenet.cloud";

    public HumanGateAckValidator()
    {
        When(x => x.Present, () =>
        {
            RuleFor(x => x.Actor)
                .NotEmpty()
                .WithMessage("human_gate.ack.actor is required when present is true");

            RuleFor(x => x.AckTimestampUtc)
                .NotNull()
                .WithMessage("human_gate.ack.ack_timestamp_utc is required when present is true");
        });
    }
}
