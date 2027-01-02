using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text.Json;
using EscrowSettlementEntity = global::Fabric.Data.Data.Models.EscrowSettlementEntity;
using KoreNet.API.Models;
using Microsoft.IdentityModel.Tokens;

namespace KoreNet.API.Services;

public sealed record InternalDecision(string Actor, string Reason, string Reference,
    string? Evidence, string Kind, string Item, string Revision, DateTime RecordedAt,
    UsdValuation? Valuation = null);

public sealed record UsdValuation(decimal Amount, decimal Rate, string Currency, DateTime ObservedAt, string Source);

/// Internal human approvals and Node Desk adjudication. Neither is a signature or bank credit.
public static class SigningApprovalPolicy
{
    public const string Owner = "bryan@korenet.cloud";
    public const string Agent = "iron-sheikh";
    public const decimal Limit = 1_000_000_000m;
    public static bool InBand(decimal amount, string? currency, bool owner = false) =>
        amount > 0 && amount < Limit && (owner
            ? string.Equals(currency?.Trim(), "USD", StringComparison.OrdinalIgnoreCase)
            : currency?.Trim().ToUpperInvariant() is "ZAR" or "USD" or "EUR");

    public static UsdValuation? ValueAtRate(decimal amount, string currency, decimal rate,
        DateTime observedAt, DateTime now, string source)
    {
        if (amount <= 0 || rate <= 0 || currency.Length != 3 || !currency.All(char.IsAsciiLetter)
            || observedAt > now.AddMinutes(1) || observedAt < now.AddMinutes(-15)
            || source is not ("USD_DENOMINATION" or "FABRIC_FX_RATES")
            || (source == "USD_DENOMINATION" && (currency != "USD" || rate != 1m))) return null;
        try
        {
            var value = checked(amount * rate);
            return value > 0 && value < Limit
                ? new UsdValuation(value, rate, currency, observedAt, source) : null;
        }
        catch (OverflowException) { return null; }
    }

    public static async Task<UsdValuation?> OwnerValueAsync(decimal amount, string? currency,
        IConfiguration config, CancellationToken ct = default)
    {
        var ccy = currency?.Trim().ToUpperInvariant() ?? "";
        var now = DateTime.UtcNow;
        if (ccy == "USD") return ValueAtRate(amount, ccy, 1m, now, now, "USD_DENOMINATION");
        if (amount <= 0 || ccy.Length != 3 || !ccy.All(char.IsAsciiLetter)) return null;
        var connectionString = config.GetConnectionString("FabricDb");
        if (string.IsNullOrWhiteSpace(connectionString)) return null;
        try
        {
            await using var connection = new Microsoft.Data.SqlClient.SqlConnection(connectionString);
            await connection.OpenAsync(ct);
            await using var command = connection.CreateCommand();
            command.CommandTimeout = 10;
            command.CommandText = """
                SELECT TOP (1) rate, updated_at, from_currency
                FROM fx_rates
                WHERE (from_currency = @currency AND to_currency = 'USD')
                   OR (from_currency = 'USD' AND to_currency = @currency)
                ORDER BY updated_at DESC
                """;
            command.Parameters.AddWithValue("@currency", ccy);
            await using var reader = await command.ExecuteReaderAsync(ct);
            if (!await reader.ReadAsync(ct) || reader.IsDBNull(0) || reader.IsDBNull(1)) return null;
            var rate = reader.GetDecimal(0);
            if (rate <= 0) return null;
            if (!string.Equals(reader.GetString(2), ccy, StringComparison.OrdinalIgnoreCase)) rate = 1m / rate;
            var observedAt = DateTime.SpecifyKind(reader.GetDateTime(1), DateTimeKind.Utc);
            return ValueAtRate(amount, ccy, rate, observedAt, now, "FABRIC_FX_RATES");
        }
        catch (Exception ex) when (ex is Microsoft.Data.SqlClient.SqlException or InvalidOperationException
            or OverflowException or InvalidCastException) { return null; }
    }

    private static string? Human(IConfiguration config, string? tenant, string? oid)
    {
        if (!Guid.TryParse(config["AzureAd:TenantId"] ?? config["AZURE_TENANT_ID"], out var expected)
            || expected == Guid.Empty || !Guid.TryParse(tenant, out var actual) || actual != expected
            || !Guid.TryParse(oid, out var id) || id == Guid.Empty) return null;
        var roster = EscrowSignerRoster.Load(config);
        var matches = roster.Where(e => Guid.TryParse(e.EntraObjectId, out var parsed) && parsed == id).ToArray();
        if (matches.Length != 1) return null;
        var actor = matches[0].SignerId.ToLowerInvariant();
        return (actor is Owner or "buddyf@korenet.cloud" or "guy@korenet.cloud")
            && roster.Count(e => string.Equals(e.SignerId, actor, StringComparison.OrdinalIgnoreCase)) == 1
            && (actor != Owner || EscrowSignerRoster.IsOwnerRole(matches[0].Role)) ? actor : null;
    }

    // Accept only a delegated, tenant-bound Entra user. An originator string or service JWT never suffices.
    public static bool OwnerInitiated(IConfiguration config, ClaimsPrincipal? user, string? maker)
    {
        if (user?.Identity?.IsAuthenticated != true || string.IsNullOrWhiteSpace(maker)) return false;
        var tid = user.FindFirst("tid")?.Value ?? user.FindFirst("http://schemas.microsoft.com/identity/claims/tenantid")?.Value;
        var issuer = user.FindFirst("iss")?.Value;
        var scope = user.FindFirst("scp")?.Value ?? user.FindFirst("http://schemas.microsoft.com/identity/claims/scope")?.Value;
        var oid = EscrowSignerRoster.ResolveCallerObjectId(user);
        if (string.IsNullOrWhiteSpace(scope) ||
            (issuer != $"https://login.microsoftonline.com/{tid}/v2.0" && issuer != $"https://sts.windows.net/{tid}/")
            || Human(config, tid, oid) != Owner) return false;
        return new[] { oid, user.FindFirst("sub")?.Value, user.FindFirst(ClaimTypes.NameIdentifier)?.Value,
            Owner, "bryan@korecollective.co.za" }.Contains(maker, StringComparer.OrdinalIgnoreCase);
    }

    public static string Revision(object value) =>
        Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(value)));

    public static string EscrowRevision(EscrowSettlementEntity e) => Revision(new
    {
        e.EscrowId, e.Uetr, e.Amount, e.Currency, e.BeneficiaryAccountNumber, e.BeneficiaryBankName,
        e.BeneficiaryRoutingNumber, e.Purpose, e.TreasuryHoldId, e.EscrowContractHash,
        e.TreasurySignature, e.LegalSignature, e.FinalStatus, e.UpdatedAt
    });

    // Immutable settlement identity is separate from the review version (which includes mutable state).
    private static string Binding(EscrowSettlementEntity e) => Revision(new
    {
        e.EscrowId, e.Uetr, Amount = e.Amount.ToString("G29", System.Globalization.CultureInfo.InvariantCulture),
        e.Currency, e.BeneficiaryAccountNumber, e.BeneficiaryBankName, e.BeneficiaryRoutingNumber,
        e.Purpose, e.TreasuryHoldId, e.EscrowContractHash
    });

    private sealed record Record(string Binding, InternalDecision Decision);
    public static string Store(EscrowSettlementEntity e, InternalDecision decision) =>
        JsonSerializer.Serialize(new Record(Binding(e), decision));

    public static string? Authority(EscrowSettlementEntity e)
    {
        if (string.IsNullOrWhiteSpace(e.SignoffApproval)) return null;
        var saved = JsonSerializer.Deserialize<Record>(e.SignoffApproval);
        if (saved?.Binding != Binding(e) || saved.Decision.Item != e.EscrowId)
            throw new InvalidOperationException("Escrow changed after approval.");
        return saved.Decision.Kind switch
        {
            "initiation" when saved.Decision.Actor == Owner &&
                (saved.Decision.Valuation is { } value
                    ? ValueAtRate(e.Amount, e.Currency.Trim().ToUpperInvariant(), value.Rate, value.ObservedAt,
                        saved.Decision.RecordedAt, value.Source)?.Amount == value.Amount
                        && value.Currency == e.Currency.Trim().ToUpperInvariant()
                    : InBand(e.Amount, e.Currency, true)) => "OWNER_INITIATED",
            "escrow" when saved.Decision.Actor == Agent && InBand(e.Amount, e.Currency)
                && !string.IsNullOrWhiteSpace(saved.Decision.Evidence) => "IRON_SHEIKH_APPROVED",
            "escrow" when saved.Decision.Actor is Owner or "buddyf@korenet.cloud" or "guy@korenet.cloud"
                => "INTERNAL_OVERRIDE_APPROVED",
            _ => throw new InvalidOperationException("Invalid internal approval.")
        };
    }

    public static bool Open(EscrowSettlementEntity e) =>
        e.FinalStatus == "INITIATED_AWAITING_BANK_CONFIRMATION"
        && e.Amount > 0 && !string.IsNullOrWhiteSpace(e.Uetr) && !string.IsNullOrWhiteSpace(e.TreasuryHoldId)
        && string.IsNullOrEmpty(e.SignoffApproval) && string.IsNullOrWhiteSpace(e.ErrorMessage);

    // The signed portal actor must be independent of the escrow's sign-off legs.
    // Resolve the verified actor against the current roster (not caller-supplied
    // roles or the service transport identity). Owner initiation and independently
    // signed Iron Sheikh decisions retain their separate authorization paths.
    public static bool HumanEscrowOverrideAllowed(IConfiguration config, EscrowSettlementEntity row, string actor)
    {
        if (actor is not (Owner or "buddyf@korenet.cloud" or "guy@korenet.cloud") || !Open(row))
            return false;

        var entries = EscrowSignerRoster.Load(config)
            .Where(e => string.Equals(e.SignerId, actor, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (entries.Length != 1 || !Guid.TryParse(entries[0].EntraObjectId, out var objectId)
            || objectId == Guid.Empty)
            return false;

        var treasurySigned = !string.IsNullOrEmpty(row.TreasurySignature);
        var legalSigned = !string.IsNullOrEmpty(row.LegalSignature);
        if (treasurySigned && legalSigned) return false;

        // An existing signature with no identifiable signer cannot establish
        // independence. Current sign-off records use "Name <signer-id>".
        bool IndependentSignature(bool signed, string? recorded)
        {
            if (!signed) return true;
            if (string.IsNullOrWhiteSpace(recorded)) return false;
            // A display name alone cannot prove that the recorded actor is different.
            return System.Net.Mail.MailAddress.TryCreate(recorded.Trim(), out var address)
                && !string.Equals(address.Address, actor, StringComparison.OrdinalIgnoreCase);
        }

        if (!IndependentSignature(treasurySigned, row.TreasurySignerName)
            || !IndependentSignature(legalSigned, row.LegalSignerName))
            return false;

        var role = EscrowSignerRoster.MapRosterRoleToSignOffRole(entries[0].Role);
        if ((!treasurySigned && role is ("Treasury_Signer" or "Owner_Signer" or "Dual_Signer"))
            || (!legalSigned && role is ("Legal_Signer" or "Owner_Signer" or "Dual_Signer")))
            return false;

        return true;
    }

    public static bool BankReview(ApprovalRequest r) =>
        r.PaymentType is "bank_transfer" or "bank_transfer_review" && r.Status == ApprovalStatus.Pending
        && r.Amount > 0 && r.ExpiresAt > DateTime.UtcNow && !r.Votes.Any(v => v.Decision == VoteDecision.Reject);

    // Validate using separate pinned public keys. Never use a key, URL or algorithm supplied by the caller.
    public static InternalDecision? Verify(IConfiguration config, string? token, bool read = false)
    {
        if (string.IsNullOrEmpty(token) || token.Length > 16384) return null;
        try
        {
            var handler = new JwtSecurityTokenHandler { MapInboundClaims = false };
            var issuer = handler.ReadJwtToken(token).Issuer;
            if (issuer is not ("signing-portal" or Agent)) return null;
            var agent = issuer == Agent;
            var pem = config[agent ? "Signing:IronSheikhPublicKey" : "Signing:PortalPublicKey"];
            var otherPem = config[agent ? "Signing:PortalPublicKey" : "Signing:IronSheikhPublicKey"];
            if (string.IsNullOrWhiteSpace(pem) || pem == otherPem)
                return null;
            using var rsa = RSA.Create();
            rsa.ImportFromPem(pem);
            if (rsa.KeySize < 2048) return null;
            // PEM text can differ while representing the same RSA public key.
            // Compare canonical public-key encodings, not the supplied text.
            if (!string.IsNullOrWhiteSpace(otherPem))
            {
                using var other = RSA.Create();
                other.ImportFromPem(otherPem);
                if (CryptographicOperations.FixedTimeEquals(
                    rsa.ExportSubjectPublicKeyInfo(), other.ExportSubjectPublicKeyInfo()))
                    return null;
            }
            var claims = handler.ValidateToken(token, new TokenValidationParameters
            {
                ValidateIssuer = true, ValidateAudience = true, RequireExpirationTime = true,
                ValidIssuer = issuer, ValidAudience = "korenet-internal-approval",
                ValidateIssuerSigningKey = true,
                // The imported RSA instance is disposed at the end of this call. A
                // cached provider can retain it and fail subsequent checks of this key.
                IssuerSigningKey = new RsaSecurityKey(rsa)
                {
                    CryptoProviderFactory = new CryptoProviderFactory { CacheSignatureProviders = false }
                },
                ValidAlgorithms = new[] { SecurityAlgorithms.RsaSha256 },
                ClockSkew = TimeSpan.Zero, ValidateLifetime = true
            }, out var valid);
            var jwt = (JwtSecurityToken)valid;
            string? Get(string k) => claims.FindFirst(k)?.Value;
            if (jwt.IssuedAt > DateTime.UtcNow || jwt.ValidTo <= jwt.IssuedAt ||
                jwt.ValidTo - jwt.IssuedAt > TimeSpan.FromMinutes(5) ||
                Get("decision") != (read ? "READ" : "APPROVED") ||
                new[] { "reason", "jti", "kind", "item", "revision", "sub" }
                    .Any(k => string.IsNullOrWhiteSpace(Get(k)) || Get(k)!.Length > 500)) return null;
            if (agent)
            {
                if (Get("sub") != Agent || !read && (string.IsNullOrWhiteSpace(Get("evidence"))
                    || Get("evidence")!.Length > 500 || !jwt.Payload.TryGetValue("fabricated", out var flag)
                    || flag is not false)) return null;
            }
            else if (Human(config, Get("tid"), Get("oid")) != Get("sub")) return null;
            return new(Get("sub")!, Get("reason")!, Get("jti")!, Get("evidence"),
                Get("kind")!, Get("item")!, Get("revision")!, DateTime.UtcNow);
        }
        catch (Exception ex) when (ex is ArgumentException or SecurityTokenException or CryptographicException
            or FormatException or JsonException or InvalidOperationException) { return null; }
    }
}
