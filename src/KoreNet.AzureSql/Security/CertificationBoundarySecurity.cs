using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Grpc.Core;

namespace KoreNet.AzureSql.Security;

/// <summary>Operational role required at the certification/audit boundary.</summary>
public enum CertificationBoundaryRole
{
    EvidenceProducer,
    Assessor,
    Certifier,
    Auditor,
}

/// <summary>The validated caller identity. Unauthenticated local/dev callers never keep a supplied name.</summary>
public readonly record struct CertificationCaller(string Identity, bool IsAuthenticated);

/// <summary>
/// Identity sets for the certification boundary. Certifier and auditor sets are
/// required to be disjoint; overlap is treated as invalid security configuration.
/// </summary>
public sealed class CertificationBoundaryRoleMap
{
    public static CertificationBoundaryRoleMap Empty { get; } = new();

    public CertificationBoundaryRoleMap(
        IEnumerable<string>? evidenceProducers = null,
        IEnumerable<string>? assessors = null,
        IEnumerable<string>? certifiers = null,
        IEnumerable<string>? auditors = null)
    {
        EvidenceProducers = Normalise(evidenceProducers);
        Assessors = Normalise(assessors);
        Certifiers = Normalise(certifiers);
        Auditors = Normalise(auditors);
    }

    public IReadOnlySet<string> EvidenceProducers { get; }
    public IReadOnlySet<string> Assessors { get; }
    public IReadOnlySet<string> Certifiers { get; }
    public IReadOnlySet<string> Auditors { get; }

    public bool CertifierAuditorOverlap => Certifiers.Overlaps(Auditors);

    public IReadOnlySet<string> SetFor(CertificationBoundaryRole role) => role switch
    {
        CertificationBoundaryRole.EvidenceProducer => EvidenceProducers,
        CertificationBoundaryRole.Assessor => Assessors,
        CertificationBoundaryRole.Certifier => Certifiers,
        CertificationBoundaryRole.Auditor => Auditors,
        _ => throw new ArgumentOutOfRangeException(nameof(role), role, null),
    };

    private static IReadOnlySet<string> Normalise(IEnumerable<string>? identities) =>
        identities is null
            ? new HashSet<string>(StringComparer.Ordinal)
            : new HashSet<string>(
                identities.Where(i => !string.IsNullOrWhiteSpace(i)).Select(i => i.Trim()),
                StringComparer.Ordinal);
}

/// <summary>
/// HMAC caller authentication and role authorisation for the Omega/MQSGA boundary.
/// </summary>
/// <remarks>
/// Wire format: callers send x-kore-caller, x-kore-caller-timestamp,
/// x-kore-caller-nonce and x-kore-caller-proof. The proof is the hex or base64
/// HMAC-SHA256 of UTF8(caller + timestamp + nonce), using the exact timestamp
/// header value in the signed payload. The timestamp may be ISO-8601 or Unix
/// seconds and is accepted within five minutes of server time.
/// </remarks>
public sealed class CertificationBoundarySecurity
{
    public const string CallerHeader = "x-kore-caller";
    public const string ProofHeader = "x-kore-caller-proof";
    public const string TimestampHeader = "x-kore-caller-timestamp";
    public const string NonceHeader = "x-kore-caller-nonce";
    public const string HmacKeyEnvironmentVariable = "KORENET_CERT_CALLER_HMAC_KEY_B64";
    public const string RoleMapEnvironmentVariable = "KORENET_CERT_ROLE_MAP";

    private static readonly TimeSpan MaximumTimestampSkew = TimeSpan.FromMinutes(5);

    /// <summary>
    /// Explicitly open instance for unit tests and non-host embedding. The real
    /// host never uses this instance; it builds one from environment configuration.
    /// </summary>
    public static CertificationBoundarySecurity AllowUnauthenticated { get; } =
        new(null, failClosed: false, CertificationBoundaryRoleMap.Empty);

    private readonly byte[]? _callerHmacKey;
    private readonly bool _keyConfigurationError;
    private readonly bool _roleMapConfigurationError;
    private readonly bool _failClosed;
    private readonly CertificationBoundaryRoleMap _roles;
    private readonly TimeProvider _timeProvider;

    public CertificationBoundarySecurity(
        byte[]? callerHmacKey,
        bool failClosed,
        CertificationBoundaryRoleMap? roleMap = null,
        bool keyConfigurationError = false,
        bool roleMapConfigurationError = false,
        TimeProvider? timeProvider = null)
    {
        _callerHmacKey = callerHmacKey?.ToArray();
        _failClosed = failClosed;
        _roles = roleMap ?? CertificationBoundaryRoleMap.Empty;
        _keyConfigurationError = keyConfigurationError;
        _roleMapConfigurationError = roleMapConfigurationError;
        _timeProvider = timeProvider ?? TimeProvider.System;
    }

    public bool HmacKeyConfigured => _callerHmacKey is not null && !_keyConfigurationError;
    public bool FailClosed => _failClosed;

    /// <summary>Builds the boundary policy from host environment variables.</summary>
    public static CertificationBoundarySecurity FromEnvironment(
        string? environmentName,
        Func<string, string?>? getEnvironmentVariable = null)
    {
        getEnvironmentVariable ??= Environment.GetEnvironmentVariable;
        var failClosed = string.Equals(environmentName, "Production", StringComparison.OrdinalIgnoreCase);

        byte[]? key = null;
        var keyError = false;
        var keyB64 = getEnvironmentVariable(HmacKeyEnvironmentVariable);
        if (!string.IsNullOrWhiteSpace(keyB64))
        {
            try
            {
                key = Convert.FromBase64String(keyB64);
            }
            catch (FormatException)
            {
                keyError = true;
            }
        }

        var (roles, roleError) = ParseRoleMap(getEnvironmentVariable);
        return new CertificationBoundarySecurity(
            key, failClosed, roles, keyError, roleError);
    }

    /// <summary>
    /// Resolves a caller name for audit attribution. A header name is accepted
    /// only when its proof validates; otherwise attribution falls back rather
    /// than trusting self-assertion.
    /// </summary>
    public CertificationCaller ResolveCaller(ServerCallContext context) =>
        TryValidateCaller(context, out var caller, out _)
            ? new CertificationCaller(caller, true)
            : new CertificationCaller("korenet-certification-service", false);

    /// <summary>Requires a validated caller and membership of the requested operational role.</summary>
    public CertificationCaller RequireRole(ServerCallContext context, CertificationBoundaryRole role)
    {
        if (!TryValidateCaller(context, out var caller, out var failure))
        {
            if (AuthenticationRequired)
            {
                throw Unauthenticated(failure);
            }

            // Local/development embedding with no configured key remains usable,
            // but the self-asserted name is still not trusted.
            var fallback = new CertificationCaller("korenet-certification-service", false);
            RequireRoleMembership(fallback.Identity, role);
            return fallback;
        }

        RequireRoleMembership(caller, role);
        return new CertificationCaller(caller, true);
    }

    /// <summary>Requires a domain identity supplied in a request to belong to the same configured role.</summary>
    public void RequireIdentityInRole(
        string identity, CertificationBoundaryRole role, string fieldName)
    {
        if (string.IsNullOrWhiteSpace(identity))
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument, $"{fieldName} is required"));
        }
        RequireRoleMembership(identity, role);
    }

    private bool AuthenticationRequired =>
        _failClosed || _callerHmacKey is not null || _keyConfigurationError;

    private bool TryValidateCaller(
        ServerCallContext context, out string caller, out string failure)
    {
        caller = string.Empty;
        failure = "caller credential is not configured";

        if (_keyConfigurationError)
        {
            failure = "caller HMAC key configuration is invalid";
            return false;
        }
        if (_callerHmacKey is null)
        {
            failure = "caller HMAC key is not configured";
            return false;
        }

        var headers = context.RequestHeaders;
        var callerValue = Header(headers, CallerHeader);
        var proofValue = Header(headers, ProofHeader);
        var timestampValue = Header(headers, TimestampHeader);
        var nonceValue = Header(headers, NonceHeader);

        if (string.IsNullOrWhiteSpace(callerValue)
            || string.IsNullOrWhiteSpace(proofValue)
            || string.IsNullOrWhiteSpace(timestampValue)
            || string.IsNullOrWhiteSpace(nonceValue))
        {
            failure = "missing signed caller credential headers";
            return false;
        }

        if (!TryParseTimestamp(timestampValue, out var timestamp))
        {
            failure = "caller credential timestamp is invalid";
            return false;
        }

        var now = _timeProvider.GetUtcNow();
        if ((now - timestamp).Duration() > MaximumTimestampSkew)
        {
            failure = "caller credential timestamp is outside the permitted five-minute skew";
            return false;
        }

        if (!TryDecodeProof(proofValue, out var suppliedProof))
        {
            failure = "caller credential proof is malformed";
            return false;
        }

        var payload = Encoding.UTF8.GetBytes(callerValue + timestampValue + nonceValue);
        var expectedProof = HMACSHA256.HashData(_callerHmacKey, payload);
        if (!CryptographicOperations.FixedTimeEquals(expectedProof, suppliedProof))
        {
            failure = "caller credential proof is invalid";
            return false;
        }

        caller = callerValue;
        failure = string.Empty;
        return true;
    }

    private void RequireRoleMembership(string identity, CertificationBoundaryRole role)
    {
        if (_roleMapConfigurationError)
        {
            throw PermissionDenied("certification boundary role map is invalid");
        }

        if (role is CertificationBoundaryRole.Certifier or CertificationBoundaryRole.Auditor
            && _roles.CertifierAuditorOverlap)
        {
            // This invariant is security configuration, not a request property:
            // an identity set that allows one party to certify and audit itself
            // must never become operational merely because the HMAC proof is valid.
            throw PermissionDenied("certifier and auditor identity sets overlap");
        }

        var required = _roles.SetFor(role);
        if (required.Count == 0)
        {
            if (_failClosed)
            {
                throw PermissionDenied($"certification boundary role '{role}' is not configured");
            }
            return;
        }

        if (!required.Contains(identity))
        {
            throw PermissionDenied($"caller is not authorised for certification boundary role '{role}'");
        }
    }

    private static string? Header(Metadata? headers, string key) =>
        headers?.FirstOrDefault(h => string.Equals(h.Key, key, StringComparison.OrdinalIgnoreCase))?.Value;

    private static bool TryParseTimestamp(string value, out DateTimeOffset timestamp)
    {
        if (long.TryParse(value, NumberStyles.None, CultureInfo.InvariantCulture, out var unixSeconds)
            && value.Length >= 10)
        {
            timestamp = DateTimeOffset.FromUnixTimeSeconds(unixSeconds);
            return true;
        }

        return DateTimeOffset.TryParse(
            value, CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind, out timestamp);
    }

    private static bool TryDecodeProof(string value, out byte[] proof)
    {
        proof = [];
        try
        {
            if (value.Length == 64 && value.All(Uri.IsHexDigit))
            {
                proof = Convert.FromHexString(value);
                return true;
            }
            proof = Convert.FromBase64String(value);
            return proof.Length == 32;
        }
        catch (FormatException)
        {
            proof = [];
            return false;
        }
    }

    private static (CertificationBoundaryRoleMap Roles, bool Error) ParseRoleMap(
        Func<string, string?> getEnvironmentVariable)
    {
        var json = getEnvironmentVariable(RoleMapEnvironmentVariable);
        if (!string.IsNullOrWhiteSpace(json))
        {
            try
            {
                using var document = JsonDocument.Parse(json);
                if (document.RootElement.ValueKind != JsonValueKind.Object)
                {
                    return (CertificationBoundaryRoleMap.Empty, true);
                }

                return (new CertificationBoundaryRoleMap(
                    ReadIdentities(document.RootElement, "evidence-producer", "evidence-producers", "evidenceProducer", "evidenceProducers"),
                    ReadIdentities(document.RootElement, "assessor", "assessors"),
                    ReadIdentities(document.RootElement, "certifier", "certifiers"),
                    ReadIdentities(document.RootElement, "auditor", "auditors")), false);
            }
            catch (JsonException)
            {
                return (CertificationBoundaryRoleMap.Empty, true);
            }
            catch (InvalidOperationException)
            {
                return (CertificationBoundaryRoleMap.Empty, true);
            }
        }

        return (new CertificationBoundaryRoleMap(
            SplitIdentities(getEnvironmentVariable("KORENET_CERT_EVIDENCE_PRODUCERS")),
            SplitIdentities(getEnvironmentVariable("KORENET_CERT_ASSESSORS")),
            SplitIdentities(getEnvironmentVariable("KORENET_CERT_CERTIFIERS")),
            SplitIdentities(getEnvironmentVariable("KORENET_CERT_AUDITORS"))), false);
    }

    private static IEnumerable<string> ReadIdentities(JsonElement root, params string[] names)
    {
        foreach (var property in root.EnumerateObject())
        {
            if (!names.Any(n => string.Equals(n, property.Name, StringComparison.OrdinalIgnoreCase)))
            {
                continue;
            }

            if (property.Value.ValueKind == JsonValueKind.Array)
            {
                var values = new List<string>();
                foreach (var item in property.Value.EnumerateArray())
                {
                    if (item.ValueKind != JsonValueKind.String)
                    {
                        throw new InvalidOperationException("role identity entries must be strings");
                    }
                    values.Add(item.GetString() ?? string.Empty);
                }
                return values;
            }

            if (property.Value.ValueKind == JsonValueKind.String)
            {
                return SplitIdentities(property.Value.GetString());
            }

            throw new InvalidOperationException("role identity entries must be an array or string");
        }

        return [];
    }

    private static IEnumerable<string> SplitIdentities(string? value) =>
        string.IsNullOrWhiteSpace(value)
            ? []
            : value.Split([';', ','], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

    private static RpcException Unauthenticated(string detail) =>
        new(new Status(StatusCode.Unauthenticated, detail));

    private static RpcException PermissionDenied(string detail) =>
        new(new Status(StatusCode.PermissionDenied, detail));
}
