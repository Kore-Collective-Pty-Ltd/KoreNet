using System.Text.Json.Nodes;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Credential Policy Engine (§48) — pure, deterministic, no I/O.
///
/// Derives the credential set a Desired State Manifest requires
/// (modules → workload_identity, apis → mtls_cert, connectors → client_cert,
/// signing needs → signing_cert, database encryption → encryption_cert,
/// identity → kore_id), decides which types are approval-gated, and validates
/// individual issuance requests. It emits requirement descriptors only —
/// secret material never enters this engine or the module; issuance output is
/// an env-scoped kv:// Key Vault / Workload Identity reference.
/// </summary>
public static class CredentialPolicyEngine
{
    /// <summary>Credential types the factory can issue (§48).</summary>
    public static readonly IReadOnlySet<string> CredTypes =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "kore_id", "managed_identity", "workload_identity", "service_principal",
            "client_cert", "mtls_cert", "signing_cert", "encryption_cert"
        };

    /// <summary>Credential request lifecycle states.</summary>
    public static readonly IReadOnlySet<string> States =
        new HashSet<string>(StringComparer.Ordinal)
        { "REQUESTED", "ISSUED", "ROTATING", "REVOKED", "EXPIRED" };

    /// <summary>Types whose material carries a certificate-style lifetime.</summary>
    private static readonly IReadOnlySet<string> CertTypes =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        { "client_cert", "mtls_cert", "signing_cert", "encryption_cert" };

    /// <summary>Certificate + service-principal material lifetime.</summary>
    public const int MaterialValidityDays = 365;

    /// <summary>Rotation becomes due this many days before expiry.</summary>
    public const int RotationLeadDays = 30;

    /// <summary>One derived credential requirement: what to issue, for whom, why.</summary>
    public record CredentialRequirement(string CredType, string Subject, string Purpose);

    /// <summary>
    /// Derive the required credential set from a DSM (JsonNode — the whole
    /// manifest object, or a sub-object carrying the relevant sections).
    /// Deterministic, deduplicated on (credType, subject).
    /// </summary>
    public static List<CredentialRequirement> RequiredCredentials(JsonNode? manifest)
    {
        var requirements = new List<CredentialRequirement>();
        if (manifest is not JsonObject root) return requirements;
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        void Add(string credType, string? subject, string purpose)
        {
            if (string.IsNullOrWhiteSpace(subject)) return;
            if (seen.Add($"{credType}|{subject.Trim()}"))
                requirements.Add(new CredentialRequirement(credType, subject!.Trim(), purpose));
        }

        // KoreID — canonical identity credential whenever an identity section exists.
        if (root["identity"] is JsonObject identity && identity.Count > 0)
            Add("kore_id",
                Field(identity, "entityName", "name")
                ?? Field(root["metadata"], "onboardingId"),
                "canonical KoreID identity");

        // Workload identity per module — fleet posture is a per-module identity surface.
        foreach (var module in Entries(root["modules"]))
            Add("workload_identity", Field(module, "moduleKey", "name"),
                "module workload identity");

        // APIs terminate inbound mTLS; connectors carry outbound client certs.
        foreach (var api in Entries(root["apis"]))
            Add("mtls_cert", Field(api, "name"), "inbound mTLS termination");
        foreach (var connector in Entries(root["connectors"]))
            Add("client_cert", Field(connector, "name"), "outbound client authentication");

        // Signing needs — any manifest entry declaring a signing capability.
        foreach (var entry in Entries(root["security"]).Concat(Entries(root["credentials"])))
        {
            var descriptor = $"{Field(entry, "type")}|{Field(entry, "name")}";
            if (descriptor.Contains("sign", StringComparison.OrdinalIgnoreCase)
                || Truthy(entry, "signing") || Truthy(entry, "signingRequired"))
                Add("signing_cert", Field(entry, "name"), "document/transaction signing");
        }

        // Database encryption — TDE material for encrypted or isolated MSSQL resources.
        if (root["databases"] is JsonObject databases)
        {
            var encryptAll = Truthy(databases, "encryption") || Truthy(databases, "tde");
            foreach (var res in Entries(databases["resources"]))
            {
                var marked = encryptAll
                    || Truthy(res?["properties"], "encryption")
                    || Truthy(res?["properties"], "tde")
                    || (Field(res, "purpose")?.Contains("encrypt", StringComparison.OrdinalIgnoreCase) ?? false)
                    || Field(res, "isolation") is "dedicated" or "database_per_tenant";
                if (marked)
                    Add("encryption_cert", Field(res, "name"), "database encryption (TDE)");
            }
        }

        // Explicit credentials section — manifest-declared types honoured directly.
        foreach (var entry in Entries(root["credentials"]))
        {
            var mapped = MapManifestCredType(Field(entry, "type"));
            if (mapped is not null)
                Add(mapped, Field(entry, "name"), "manifest-declared credential");
        }

        return requirements;
    }

    /// <summary>
    /// Approval gate (§48): signing certs always require an approver;
    /// service principals require one in production; everything else issues directly.
    /// </summary>
    public static bool ApprovalRequired(string credType, string environment)
        => string.Equals(credType, "signing_cert", StringComparison.OrdinalIgnoreCase)
           || (string.Equals(credType, "service_principal", StringComparison.OrdinalIgnoreCase)
               && string.Equals(NormaliseEnv(environment), "production", StringComparison.OrdinalIgnoreCase));

    /// <summary>
    /// Validate a single issuance request. Fail closed: unknown cred types,
    /// empty subjects, and production service principals without a purpose
    /// justification are rejected.
    /// </summary>
    public static List<string> ValidateRequest(string? credType, string? subject, string? purpose, string? environment)
    {
        var errors = new List<string>();
        if (string.IsNullOrWhiteSpace(credType))
            errors.Add("cred_type is required");
        else if (!CredTypes.Contains(credType.Trim()))
            errors.Add($"cred_type '{credType}' is not issuable — allowed: {string.Join(", ", CredTypes.Order())}");
        if (string.IsNullOrWhiteSpace(subject))
            errors.Add("subject is required — a credential always binds to a named workload or resource");
        if (string.Equals(credType?.Trim(), "service_principal", StringComparison.OrdinalIgnoreCase)
            && string.Equals(NormaliseEnv(environment), "production", StringComparison.OrdinalIgnoreCase)
            && string.IsNullOrWhiteSpace(purpose))
            errors.Add("production service_principal requires a justification in purpose");
        return errors;
    }

    /// <summary>
    /// Issuance lifetime policy: cert types and service principals carry 1y
    /// material with rotation due 30d before expiry; KoreID and managed /
    /// workload identities are platform-managed and never expire here.
    /// </summary>
    public static (DateTime? ExpiresAt, DateTime? RotationDue) ExpiryPolicy(string credType, DateTime issuedAtUtc)
    {
        if (CertTypes.Contains(credType)
            || string.Equals(credType, "service_principal", StringComparison.OrdinalIgnoreCase))
            return (issuedAtUtc.AddDays(MaterialValidityDays),
                    issuedAtUtc.AddDays(MaterialValidityDays - RotationLeadDays));
        return (null, null);
    }

    /// <summary>
    /// The ONLY artefact the factory emits — an environment-scoped Key Vault /
    /// Workload Identity reference. The trailing guid is the version segment,
    /// regenerated on rotation. Never material, never a secret.
    /// </summary>
    public static string KeyVaultRef(string? environment, string onboardingId, string credType, Guid version)
        => $"kv://korenet-{NormaliseEnv(environment)}/credentials/{onboardingId}/{credType.ToLowerInvariant()}/{version:N}";

    /// <summary>Normalise the environment scope (empty → production).</summary>
    public static string NormaliseEnv(string? environment)
        => string.IsNullOrWhiteSpace(environment) ? "production" : environment.Trim().ToLowerInvariant();

    /// <summary>Map a manifest credentials-section type onto an issuable cred type.</summary>
    private static string? MapManifestCredType(string? type) => type?.Trim().ToLowerInvariant() switch
    {
        "identity" or "koreid" or "kore_id" => "kore_id",
        "managed_identity" or "managedidentity" => "managed_identity",
        "workload_identity" or "workloadidentity" => "workload_identity",
        "service_principal" or "serviceprincipal" or "sp" => "service_principal",
        "certificate" or "mtls" or "mtls_cert" => "mtls_cert",
        "client_cert" or "client_certificate" => "client_cert",
        "signing" or "signing_cert" => "signing_cert",
        "encryption" or "encryption_cert" => "encryption_cert",
        _ => null
    };

    private static IEnumerable<JsonNode?> Entries(JsonNode? node)
        => node is JsonArray arr ? arr : Enumerable.Empty<JsonNode?>();

    private static string? Field(JsonNode? node, params string[] names)
    {
        if (node is JsonObject o)
            foreach (var name in names)
                if (o[name] is JsonValue v && v.TryGetValue<string>(out var s) && !string.IsNullOrWhiteSpace(s))
                    return s;
        if (node is JsonValue sv && sv.TryGetValue<string>(out var str) && !string.IsNullOrWhiteSpace(str))
            return str;
        return null;
    }

    private static bool Truthy(JsonNode? node, string? key = null)
    {
        var target = key is null ? node : (node as JsonObject)?[key];
        return target switch
        {
            JsonValue v when v.TryGetValue<bool>(out var b) => b,
            JsonValue v when v.TryGetValue<string>(out var s) =>
                s.Equals("true", StringComparison.OrdinalIgnoreCase)
                || s.Equals("yes", StringComparison.OrdinalIgnoreCase),
            _ => false
        };
    }
}
