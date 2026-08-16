using FluentValidation;
using KoreNet.Payments.SA.Application.Contracts;

namespace KoreNet.Payments.SA.Application.Validators;

public sealed class CreateTransactionValidator : AbstractValidator<CreateTransactionCommand>
{
    private static readonly HashSet<string> SupportedCurrencies = new(StringComparer.OrdinalIgnoreCase)
    {
        "ZAR", "USD", "EUR", "GBP", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL"
    };

    public CreateTransactionValidator()
    {
        RuleFor(x => x.TenantId)
            .NotEmpty()
            .WithMessage("Tenant ID is required.");

        RuleFor(x => x.Amount)
            .GreaterThan(0)
            .WithMessage("Amount must be greater than zero.")
            .PrecisionScale(19, 4, true)
            .WithMessage("Amount precision must not exceed 19 digits with 4 decimal places.");

        RuleFor(x => x.Currency)
            .NotEmpty()
            .WithMessage("Currency is required.")
            .Length(3)
            .WithMessage("Currency must be a 3-letter ISO 4217 code.")
            .Must(c => SupportedCurrencies.Contains(c))
            .WithMessage($"Currency must be one of: {string.Join(", ", SupportedCurrencies)}");

        RuleFor(x => x.TransactionType)
            .IsInEnum()
            .WithMessage("Invalid transaction type.");

        RuleFor(x => x.ClearingRail)
            .IsInEnum()
            .WithMessage("Invalid clearing rail.");

        RuleFor(x => x.Uetr)
            .NotEmpty()
            .WithMessage("UETR is required.")
            .Must(BeCanonicalUuidV4)
            .WithMessage("UETR must be a canonical RFC 4122 UUIDv4.");

        When(x => x.CreditorAccountNumber is not null, () =>
        {
            RuleFor(x => x.CreditorBranchCode)
                .NotEmpty()
                .WithMessage("Creditor branch code is required when account number is provided.");
            RuleFor(x => x.CreditorBankName)
                .NotEmpty()
                .WithMessage("Creditor bank name is required when account number is provided.");
            RuleFor(x => x.CreditorAccountHolder)
                .NotEmpty()
                .WithMessage("Creditor account holder is required when account number is provided.");
        });

        When(x => x.DebtorAccountNumber is not null, () =>
        {
            RuleFor(x => x.DebtorBranchCode)
                .NotEmpty()
                .WithMessage("Debtor branch code is required when account number is provided.");
            RuleFor(x => x.DebtorBankName)
                .NotEmpty()
                .WithMessage("Debtor bank name is required when account number is provided.");
            RuleFor(x => x.DebtorAccountHolder)
                .NotEmpty()
                .WithMessage("Debtor account holder is required when account number is provided.");
        });
    }

    private static bool BeCanonicalUuidV4(string uetr)
    {
        if (!Guid.TryParse(uetr, out var parsed))
            return false;
        var canonical = parsed.ToString("D").ToLowerInvariant();
        return string.Equals(uetr, canonical, StringComparison.Ordinal)
            && canonical[14] == '4'
            && "89ab".IndexOf(canonical[19]) >= 0;
    }
}

public sealed class AdvanceVisibilityValidator : AbstractValidator<AdvanceVisibilityCommand>
{
    public AdvanceVisibilityValidator()
    {
        RuleFor(x => x.TransactionId)
            .NotEmpty()
            .WithMessage("Transaction ID is required.");

        RuleFor(x => x.TenantId)
            .NotEmpty()
            .WithMessage("Tenant ID is required.");

        RuleFor(x => x.TargetState)
            .IsInEnum()
            .WithMessage("Invalid visibility state.");

        RuleFor(x => x.Reason)
            .NotEmpty()
            .WithMessage("Reason is required for visibility state changes.")
            .MaximumLength(1024)
            .WithMessage("Reason must not exceed 1024 characters.");
    }
}

public sealed class SettleTransactionValidator : AbstractValidator<SettleTransactionCommand>
{
    public SettleTransactionValidator()
    {
        RuleFor(x => x.TransactionId)
            .NotEmpty()
            .WithMessage("Transaction ID is required.");

        RuleFor(x => x.TenantId)
            .NotEmpty()
            .WithMessage("Tenant ID is required.");

        RuleFor(x => x.SettlementReference)
            .NotEmpty()
            .WithMessage("Settlement reference is required.")
            .MaximumLength(256)
            .WithMessage("Settlement reference must not exceed 256 characters.");

        When(x => x.SettlementAmount.HasValue, () =>
        {
            RuleFor(x => x.SettlementAmount!.Value)
                .GreaterThan(0)
                .WithMessage("Settlement amount must be greater than zero.");

            RuleFor(x => x.SettlementCurrency)
                .NotEmpty()
                .WithMessage("Settlement currency is required when settlement amount is provided.");
        });
    }
}
