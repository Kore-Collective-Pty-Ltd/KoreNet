using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for ExportRequestDto.
/// Enforces RegulatorView export-only rules.
/// </summary>
public sealed class ExportRequestValidator : AbstractValidator<ExportRequestDto>
{
    public ExportRequestValidator()
    {
        RuleFor(x => x.Format)
            .IsInEnum()
            .WithMessage("format must be a valid ExportFormat (PDF or CSV)");
    }
}

/// <summary>
/// Context for export validation including view name and user permissions.
/// </summary>
public sealed class ExportValidationContext
{
    public ExportRequestDto Request { get; set; } = new();
    public string ViewName { get; set; } = string.Empty;
    public bool HasExportPermission { get; set; }
}

/// <summary>
/// Validator for export with view context.
/// RegulatorView is export-only and requires export permission.
/// </summary>
public sealed class ExportWithContextValidator : AbstractValidator<ExportValidationContext>
{
    public ExportWithContextValidator()
    {
        RuleFor(x => x.Request)
            .NotNull()
            .WithMessage("Export request is required");

        RuleFor(x => x.ViewName)
            .NotEmpty()
            .WithMessage("View name is required");

        // RegulatorView requires export permission
        When(x => x.ViewName == "RegulatorView", () =>
        {
            RuleFor(x => x.HasExportPermission)
                .Equal(true)
                .WithMessage("RegulatorView export requires export permission");
        });

        RuleFor(x => x.Request.Format)
            .IsInEnum()
            .WithMessage("format must be a valid ExportFormat (PDF or CSV)");
    }
}
