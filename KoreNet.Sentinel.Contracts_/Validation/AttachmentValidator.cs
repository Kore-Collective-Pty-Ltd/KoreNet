using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for AttachmentDto.
/// Enforces SHA256 hash length exactly 64 characters.
/// </summary>
public sealed class AttachmentValidator : AbstractValidator<AttachmentDto>
{
    public AttachmentValidator()
    {
        RuleFor(x => x.Name)
            .NotEmpty()
            .WithMessage("attachment.name is required");

        RuleFor(x => x.Uri)
            .NotEmpty()
            .WithMessage("attachment.uri is required");

        RuleFor(x => x.Sha256)
            .NotEmpty()
            .WithMessage("attachment.sha256 is required")
            .Length(64)
            .WithMessage("attachment.sha256 must be exactly 64 characters")
            .Matches("^[a-fA-F0-9]{64}$")
            .WithMessage("attachment.sha256 must be a valid SHA256 hex string");
    }
}
