using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.API.Security;

public enum BankingPortalScopeKind
{
    Full,
    Personal,
    Bank,
    Regulator,
    Denied
}

/// <summary>
/// Resolves banking-portal login emails (e.g. fnb@korenet.vip, sarb@korenet.vip)
/// to transaction and linked-account visibility filters.
/// </summary>
public sealed class BankingPortalScope
{
    public string Email { get; init; } = string.Empty;
    public BankingPortalScopeKind Kind { get; init; } = BankingPortalScopeKind.Denied;
    public string? Regulator { get; init; }
    public IReadOnlyList<string> BankCodes { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> BankNamePatterns { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> Jurisdictions { get; init; } = Array.Empty<string>();

    public bool HasFullAccess => Kind == BankingPortalScopeKind.Full;

    public bool HasScopedAccess =>
        Kind is BankingPortalScopeKind.Bank
            or BankingPortalScopeKind.Regulator
            or BankingPortalScopeKind.Personal;

    public static BankingPortalScope Resolve(
        string? email,
        IConfiguration configuration,
        IWebHostEnvironment environment)
    {
        var normalized = NormalizeEmail(email);
        if (string.IsNullOrWhiteSpace(normalized))
        {
            return Denied(string.Empty);
        }

        var document = LoadDocument(configuration, environment);
        var defaults = document?.Defaults ?? new BankingPortalScopeDefaults();

        if (document?.FullAccessEmails?.Any(e =>
                string.Equals(NormalizeEmail(e), normalized, StringComparison.Ordinal)) == true)
        {
            return Full(normalized);
        }

        if (document?.Banks?.TryGetValue(normalized, out var bankScope) == true)
        {
            return FromBank(normalized, bankScope);
        }

        if (document?.Regulators?.TryGetValue(normalized, out var regulatorScope) == true)
        {
            return FromRegulator(normalized, regulatorScope);
        }

        var domain = normalized.Split('@', 2).LastOrDefault();
        if (string.Equals(domain, defaults.VipDomain, StringComparison.OrdinalIgnoreCase))
        {
            var local = normalized.Split('@', 2).FirstOrDefault() ?? string.Empty;
            if (TryInferVipScope(normalized, local, document, defaults, out var inferred))
            {
                return inferred;
            }

            if (defaults.FailClosedUnknownVip)
            {
                return Denied(normalized);
            }
        }

        if (string.Equals(domain, defaults.CloudDomain, StringComparison.OrdinalIgnoreCase))
        {
            return new BankingPortalScope
            {
                Email = normalized,
                Kind = BankingPortalScopeKind.Personal
            };
        }

        return Denied(normalized);
    }

    private static bool TryInferVipScope(
        string normalized,
        string localPart,
        BankingPortalScopeDocument? document,
        BankingPortalScopeDefaults defaults,
        out BankingPortalScope scope)
    {
        scope = Denied(normalized);

        if (document?.Banks is not null)
        {
            var bankMatch = document.Banks
                .FirstOrDefault(kv => string.Equals(kv.Key.Split('@').FirstOrDefault(), localPart, StringComparison.OrdinalIgnoreCase));
            if (!string.IsNullOrWhiteSpace(bankMatch.Key))
            {
                scope = FromBank(normalized, bankMatch.Value);
                return true;
            }
        }

        if (document?.Regulators is not null)
        {
            var regulatorMatch = document.Regulators
                .FirstOrDefault(kv => string.Equals(kv.Key.Split('@').FirstOrDefault(), localPart, StringComparison.OrdinalIgnoreCase));
            if (!string.IsNullOrWhiteSpace(regulatorMatch.Key))
            {
                scope = FromRegulator(normalized, regulatorMatch.Value);
                return true;
            }
        }

        return false;
    }

    private static BankingPortalScope Full(string email) => new()
    {
        Email = email,
        Kind = BankingPortalScopeKind.Full
    };

    private static BankingPortalScope Denied(string email) => new()
    {
        Email = email,
        Kind = BankingPortalScopeKind.Denied
    };

    private static BankingPortalScope FromBank(string email, BankingPortalBankScope bank) => new()
    {
        Email = email,
        Kind = BankingPortalScopeKind.Bank,
        BankCodes = NormalizeCodes(bank.BankCodes),
        BankNamePatterns = NormalizePatterns(bank.BankNamePatterns),
        Jurisdictions = NormalizeCodes(bank.Jurisdictions)
    };

    private static BankingPortalScope FromRegulator(string email, BankingPortalRegulatorScope regulator) => new()
    {
        Email = email,
        Kind = BankingPortalScopeKind.Regulator,
        Regulator = regulator.Regulator,
        BankCodes = NormalizeCodes(regulator.SupervisedBankCodes),
        BankNamePatterns = NormalizePatterns(regulator.SupervisedBankNamePatterns),
        Jurisdictions = NormalizeCodes(regulator.Jurisdictions)
    };

    private static string NormalizeEmail(string? email) =>
        Uri.UnescapeDataString(email ?? string.Empty).Trim().ToLowerInvariant();

    private static IReadOnlyList<string> NormalizeCodes(IEnumerable<string>? values) =>
        values?
            .Where(v => !string.IsNullOrWhiteSpace(v))
            .Select(v => v.Trim().ToUpperInvariant())
            .Distinct(StringComparer.Ordinal)
            .ToArray()
        ?? Array.Empty<string>();

    private static IReadOnlyList<string> NormalizePatterns(IEnumerable<string>? values) =>
        values?
            .Where(v => !string.IsNullOrWhiteSpace(v))
            .Select(v => v.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray()
        ?? Array.Empty<string>();

    private static BankingPortalScopeDocument? LoadDocument(
        IConfiguration configuration,
        IWebHostEnvironment environment)
    {
        var configuredPath = configuration["BankingPortal:ScopeConfigPath"];
        var candidates = new[]
        {
            configuredPath,
            Path.Combine(environment.ContentRootPath, "config", "banking", "portal-email-scope.yaml"),
            Path.GetFullPath(Path.Combine(environment.ContentRootPath, "..", "config", "banking", "portal-email-scope.yaml")),
        };

        var path = candidates.FirstOrDefault(p => !string.IsNullOrWhiteSpace(p) && File.Exists(p));
        if (path is null)
        {
            return null;
        }

        var yaml = File.ReadAllText(path);
        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        return deserializer.Deserialize<BankingPortalScopeDocument>(yaml);
    }
}

public sealed class BankingPortalScopeDocument
{
    public BankingPortalScopeDefaults Defaults { get; set; } = new();
    public List<string> FullAccessEmails { get; set; } = new();
    public Dictionary<string, BankingPortalBankScope> Banks { get; set; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, BankingPortalRegulatorScope> Regulators { get; set; } = new(StringComparer.OrdinalIgnoreCase);
}

public sealed class BankingPortalScopeDefaults
{
    public string VipDomain { get; set; } = "korenet.vip";
    public string CloudDomain { get; set; } = "korenet.cloud";
    public bool FailClosedUnknownVip { get; set; } = true;
}

public sealed class BankingPortalBankScope
{
    public List<string> BankCodes { get; set; } = new();
    public List<string> BankNamePatterns { get; set; } = new();
    public List<string> Jurisdictions { get; set; } = new();
}

public sealed class BankingPortalRegulatorScope
{
    public string Regulator { get; set; } = string.Empty;
    public List<string> Jurisdictions { get; set; } = new();
    public List<string> SupervisedBankCodes { get; set; } = new();
    public List<string> SupervisedBankNamePatterns { get; set; } = new();
}

/// <summary>
/// Builds SQL WHERE fragments and Dapper parameters for scoped banking BFF queries.
/// </summary>
public static class BankingPortalScopeSql
{
    public static (string WhereClause, object Parameters) LinkedAccountsFilter(BankingPortalScope scope)
    {
        if (scope.HasFullAccess)
        {
            return ("TRUE", new { email = scope.Email });
        }

        if (scope.Kind == BankingPortalScopeKind.Denied)
        {
            return ("FALSE", new { email = scope.Email });
        }

        if (scope.Kind == BankingPortalScopeKind.Personal)
        {
            return (
                "(lower(linked_by) = @email OR lower(kore_id) = @email)",
                new { email = scope.Email });
        }

        return (
            """
            (
              lower(linked_by) = @email
              OR lower(kore_id) = @email
              OR upper(COALESCE(swift_code, '')) = ANY(@bankCodes)
              OR upper(COALESCE(bank_name, '')) LIKE ANY(@bankNameLikeCodes)
              OR upper(COALESCE(jurisdiction, '')) = ANY(@jurisdictions)
            )
            """,
            new
            {
                email = scope.Email,
                bankCodes = scope.BankCodes.ToArray(),
                bankNameLikeCodes = PatternsToLikeCodes(scope.BankNamePatterns),
                jurisdictions = scope.Jurisdictions.ToArray()
            });
    }

    public static (string WhereClause, object Parameters) TransactionsFilter(BankingPortalScope scope)
    {
        if (scope.HasFullAccess)
        {
            return ("TRUE", new { email = scope.Email });
        }

        if (scope.Kind == BankingPortalScopeKind.Denied)
        {
            return ("FALSE", new { email = scope.Email });
        }

        if (scope.Kind == BankingPortalScopeKind.Personal)
        {
            return (
                """
                EXISTS (
                  SELECT 1
                  FROM linked_bank_accounts lba
                  WHERE lower(lba.linked_by) = @email OR lower(lba.kore_id) = @email
                )
                """,
                new { email = scope.Email });
        }

        return (
            """
            (
              upper(COALESCE("SenderBankCode", '')) = ANY(@bankCodes)
              OR upper(COALESCE("ReceiverBankCode", '')) = ANY(@bankCodes)
              OR upper(COALESCE("Corridor", '')) = ANY(@jurisdictions)
              OR EXISTS (
                SELECT 1
                FROM linked_bank_accounts lba
                WHERE (
                  lower(lba.linked_by) = @email
                  OR lower(lba.kore_id) = @email
                  OR upper(COALESCE(lba.swift_code, '')) = ANY(@bankCodes)
                  OR upper(COALESCE(lba.bank_name, '')) LIKE ANY(@bankNameLikeCodes)
                  OR upper(COALESCE(lba.jurisdiction, '')) = ANY(@jurisdictions)
                )
                AND (
                  upper(COALESCE("SenderBankCode", '')) LIKE '%' || upper(split_part(lba.bank_name, ' ', 1)) || '%'
                  OR upper(COALESCE("ReceiverBankCode", '')) LIKE '%' || upper(split_part(lba.bank_name, ' ', 1)) || '%'
                  OR upper(COALESCE(lba.swift_code, '')) IN (
                    upper(COALESCE("SenderBankCode", '')),
                    upper(COALESCE("ReceiverBankCode", ''))
                  )
                )
              )
            )
            """,
            new
            {
                email = scope.Email,
                bankCodes = scope.BankCodes.ToArray(),
                bankNameLikeCodes = PatternsToLikeCodes(scope.BankNamePatterns),
                jurisdictions = scope.Jurisdictions.ToArray()
            });
    }

    public static (string WhereClause, object Parameters) CardsFilter(BankingPortalScope scope)
    {
        var (accountsWhere, parameters) = LinkedAccountsFilter(scope);
        return (
            $"""
             (
               {accountsWhere.Replace("linked_by", "linked_by", StringComparison.Ordinal)}
               OR (
                 @email <> ''
                 AND (
                   lower(COALESCE("CardholderEmail", '')) = @email
                   OR lower(COALESCE("CardholderEmail", '')) = replace(@email, '@korenet.cloud', '@korecollective.co.za')
                   OR lower(COALESCE("CardholderEmail", '')) = replace(@email, '@korecollective.co.za', '@korenet.cloud')
                 )
               )
             )
             """,
            parameters);
    }

    private static string[] PatternsToLikeCodes(IReadOnlyList<string> patterns) =>
        patterns
            .Select(p => p.Replace("%", "", StringComparison.Ordinal).ToUpperInvariant())
            .Where(p => !string.IsNullOrWhiteSpace(p))
            .Select(p => $"%{p}%")
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
}
