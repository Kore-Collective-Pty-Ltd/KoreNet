using System.Collections.Frozen;
using Microsoft.Extensions.Options;

namespace KoreReconcile.Services.Connectors
{
    public interface IBankObservationEntitlements
    {
        bool Allows(BankObservationRequest request);
    }

    public sealed class BankObservationEntitlementOptions
    {
        public List<BankObservationEntitlement> Entries { get; set; } = new();
    }

    public sealed class BankObservationEntitlement
    {
        public string TenantId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public List<BankObservationOperation> Operations { get; set; } = new();
    }

    /// <summary>
    /// Matches an immutable configuration snapshot using exact ordinal strings, including
    /// UETR casing. UETRs require non-empty UUID D format; no identifiers are normalized.
    /// Tenant/entity identifiers allow 1-128 ASCII letters, digits, '-', '_', '.', ':';
    /// bank codes allow the same characters with a 32-character limit. Each requires an
    /// alphanumeric character. Correlation and causation identifiers are not grant keys.
    /// </summary>
    public sealed class ConfiguredBankObservationEntitlements : IBankObservationEntitlements
    {
        private readonly FrozenSet<Grant> _grants;

        public ConfiguredBankObservationEntitlements(IOptions<BankObservationEntitlementOptions> options)
        {
            ArgumentNullException.ThrowIfNull(options);
            var configuration = options.Value;
            if (configuration?.Entries is null)
                throw InvalidConfiguration();

            var bindings = new HashSet<Binding>();
            var grants = new HashSet<Grant>();
            foreach (var entry in configuration.Entries.ToArray())
            {
                if (entry is null)
                    throw InvalidConfiguration();

                var binding = new Binding(entry.TenantId, entry.EntityId, entry.BankCode,
                    entry.Uetr, entry.Currency, entry.Amount);
                var operations = entry.Operations?.ToArray();
                if (!IsValid(binding) || operations is not { Length: > 0 } ||
                    operations.Any(operation => !Enum.IsDefined(operation)) || !bindings.Add(binding))
                    throw InvalidConfiguration();

                foreach (var operation in operations)
                    grants.Add(new Grant(binding, operation));
            }

            _grants = grants.ToFrozenSet();
        }

        public bool Allows(BankObservationRequest request)
        {
            if (request is null || !Enum.IsDefined(request.Operation))
                return false;

            var binding = new Binding(request.TenantId, request.EntityId, request.BankCode,
                request.Uetr, request.Currency, request.Amount);
            return IsValid(binding) && _grants.Contains(new Grant(binding, request.Operation));
        }

        private static bool IsValid(Binding binding) =>
            IsToken(binding.TenantId, 128) && IsToken(binding.EntityId, 128) &&
            IsToken(binding.BankCode, 32) && binding.Amount > 0 &&
            binding.Currency is { Length: 3 } &&
            binding.Currency.All(character => character is >= 'A' and <= 'Z') &&
            binding.Uetr is { Length: 36 } &&
            Guid.TryParseExact(binding.Uetr, "D", out var parsed) && parsed != Guid.Empty;

        private static bool IsToken(string? value, int maximumLength) =>
            value is { Length: > 0 } && value.Length <= maximumLength &&
            value.Any(char.IsAsciiLetterOrDigit) &&
            value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');

        private static OptionsValidationException InvalidConfiguration() =>
            new(Options.DefaultName, typeof(BankObservationEntitlementOptions),
                new[] { "Bank observation entitlement configuration is invalid." });

        private readonly record struct Binding(
            string TenantId, string EntityId, string BankCode, string Uetr, string Currency, decimal Amount);

        private readonly record struct Grant(Binding Binding, BankObservationOperation Operation);
    }
}