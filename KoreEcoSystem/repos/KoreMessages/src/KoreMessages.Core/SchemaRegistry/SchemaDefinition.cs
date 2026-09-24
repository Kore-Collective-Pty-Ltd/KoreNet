using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreMessages.Core.SchemaRegistry;

public sealed record SchemaDefinition
{
    public required string SchemaType { get; init; }
    public required string Version { get; init; }
    public required string Description { get; init; }
    public required IReadOnlyList<string> RequiredFields { get; init; }
    public required IReadOnlyList<SchemaFieldConstraint> FieldConstraints { get; init; }
    public required string DomainOwner { get; init; }
    public required string EvidenceRetentionClass { get; init; }
    public required string DataClassification { get; init; }
    public string? PreviousVersion { get; init; }
    public string SchemaSha256 => CanonicalSchemaRegistry.ComputeSchemaHash(this);
}

public sealed record SchemaFieldConstraint(string JsonPath, JsonValueKind ExpectedKind, bool Required = true);

public sealed class CanonicalSchemaRegistry
{
    private readonly IReadOnlyDictionary<(string SchemaType, string Version), SchemaDefinition> _versions;
    private readonly IReadOnlyDictionary<string, SchemaDefinition> _current;

    public CanonicalSchemaRegistry(IEnumerable<SchemaDefinition> schemas)
    {
        ArgumentNullException.ThrowIfNull(schemas);
        var materialized = schemas.ToArray();
        foreach (var schema in materialized) ValidateDefinition(schema);
        var duplicate = materialized.GroupBy(schema => (schema.SchemaType, schema.Version))
            .FirstOrDefault(group => group.Count() > 1);
        if (duplicate is not null)
            throw new InvalidOperationException($"Duplicate schema {duplicate.Key.SchemaType} v{duplicate.Key.Version}");

        _versions = materialized.ToDictionary(schema => (schema.SchemaType, schema.Version));
        foreach (var group in materialized.GroupBy(schema => schema.SchemaType, StringComparer.Ordinal))
        {
            var ordered = group.OrderBy(schema => Version.Parse(schema.Version)).ToArray();
            if (ordered.Count(schema => schema.PreviousVersion is null) != 1 || ordered[0].PreviousVersion is not null)
                throw new InvalidOperationException($"Schema {group.Key} must have exactly one root version");
            for (var index = 1; index < ordered.Length; index++)
            {
                if (!string.Equals(ordered[index].PreviousVersion, ordered[index - 1].Version, StringComparison.Ordinal))
                    throw new InvalidOperationException(
                        $"Schema {group.Key} v{ordered[index].Version} must reference immediate predecessor v{ordered[index - 1].Version}");
            }
        }
        foreach (var schema in materialized.Where(schema => schema.PreviousVersion is not null))
        {
            if (!_versions.TryGetValue((schema.SchemaType, schema.PreviousVersion!), out var previous))
                throw new InvalidOperationException($"Previous schema {schema.SchemaType} v{schema.PreviousVersion} not found");
            EnsureBackwardCompatible(previous, schema);
        }
        _current = materialized.GroupBy(schema => schema.SchemaType, StringComparer.Ordinal)
            .ToDictionary(
                group => group.Key,
                group => group.OrderByDescending(schema => Version.Parse(schema.Version)).First(),
                StringComparer.Ordinal);
    }

    public IReadOnlyDictionary<string, SchemaDefinition> Current => _current;

    public SchemaDefinition Resolve(string schemaType, string? version = null)
    {
        if (version is null && _current.TryGetValue(schemaType, out var current)) return current;
        if (version is not null && _versions.TryGetValue((schemaType, version), out var exact)) return exact;
        throw new InvalidOperationException($"Unknown schema type/version: {schemaType} v{version ?? "current"}. Fail closed.");
    }

    public static void EnsureBackwardCompatible(SchemaDefinition previous, SchemaDefinition candidate)
    {
        if (!string.Equals(previous.SchemaType, candidate.SchemaType, StringComparison.Ordinal))
            throw new InvalidOperationException("Schema evolution cannot change schema type");
        if (Version.Parse(candidate.Version) <= Version.Parse(previous.Version))
            throw new InvalidOperationException("Schema version must increase");
        var removed = previous.RequiredFields.Except(candidate.RequiredFields, StringComparer.Ordinal).Order().ToArray();
        if (removed.Length > 0)
            throw new InvalidOperationException($"Backward-incompatible required fields removed: {string.Join(",", removed)}");
        var added = candidate.RequiredFields.Except(previous.RequiredFields, StringComparer.Ordinal).Order().ToArray();
        if (added.Length > 0)
            throw new InvalidOperationException($"Backward-incompatible required fields added: {string.Join(",", added)}");
        if (!string.Equals(previous.DomainOwner, candidate.DomainOwner, StringComparison.Ordinal))
            throw new InvalidOperationException("Schema domain owner transfer requires a separate governed process");
        foreach (var previousConstraint in previous.FieldConstraints)
        {
            var candidateConstraint = candidate.FieldConstraints.SingleOrDefault(constraint =>
                string.Equals(constraint.JsonPath, previousConstraint.JsonPath, StringComparison.Ordinal));
            if (candidateConstraint is null || candidateConstraint.ExpectedKind != previousConstraint.ExpectedKind ||
                previousConstraint.Required && !candidateConstraint.Required)
                throw new InvalidOperationException($"Backward-incompatible field constraint changed: {previousConstraint.JsonPath}");
        }
        var previousPaths = previous.FieldConstraints.Select(constraint => constraint.JsonPath).ToHashSet(StringComparer.Ordinal);
        var addedRequiredConstraints = candidate.FieldConstraints
            .Where(constraint => constraint.Required && !previousPaths.Contains(constraint.JsonPath))
            .Select(constraint => constraint.JsonPath).Order(StringComparer.Ordinal).ToArray();
        if (addedRequiredConstraints.Length > 0)
            throw new InvalidOperationException(
                $"Backward-incompatible required field constraints added: {string.Join(",", addedRequiredConstraints)}");
    }

    internal static string ComputeSchemaHash(SchemaDefinition schema)
    {
        var canonical = JsonSerializer.Serialize(new
        {
            schema.SchemaType,
            schema.Version,
            schema.Description,
            RequiredFields = schema.RequiredFields.OrderBy(field => field, StringComparer.Ordinal),
            FieldConstraints = schema.FieldConstraints.OrderBy(constraint => constraint.JsonPath, StringComparer.Ordinal),
            schema.DomainOwner,
            schema.EvidenceRetentionClass,
            schema.DataClassification,
            schema.PreviousVersion
        });
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    private static void ValidateDefinition(SchemaDefinition schema)
    {
        if (string.IsNullOrWhiteSpace(schema.SchemaType) || string.IsNullOrWhiteSpace(schema.Description) ||
            string.IsNullOrWhiteSpace(schema.DomainOwner) || string.IsNullOrWhiteSpace(schema.EvidenceRetentionClass) ||
            string.IsNullOrWhiteSpace(schema.DataClassification) || schema.RequiredFields.Count == 0 ||
            schema.FieldConstraints.Count == 0)
            throw new InvalidOperationException("Schema type, description, owner, evidence class, classification and required fields are mandatory");
        if (!Version.TryParse(schema.Version, out _)) throw new InvalidOperationException($"Invalid schema version {schema.Version}");
        if (schema.RequiredFields.Any(string.IsNullOrWhiteSpace) ||
            schema.RequiredFields.Distinct(StringComparer.Ordinal).Count() != schema.RequiredFields.Count)
            throw new InvalidOperationException("Required schema fields must be non-empty and unique");
            if (schema.FieldConstraints.Any(constraint => string.IsNullOrWhiteSpace(constraint.JsonPath) ||
                                     constraint.ExpectedKind is JsonValueKind.Undefined or JsonValueKind.Null) ||
                schema.FieldConstraints.Select(constraint => constraint.JsonPath).Distinct(StringComparer.Ordinal).Count() !=
                schema.FieldConstraints.Count)
                throw new InvalidOperationException("Schema field constraints must have unique paths and non-null JSON kinds");
    }
}

public static class KnownSchemas
{
    public static readonly SchemaDefinition Pacs008 = new()
    {
        SchemaType = "ISO20022.pacs.008", Version = "1.0",
        Description = "FI to FI Customer Credit Transfer",
        RequiredFields = new[] { "GrpHdr", "CdtTrfTxInf" },
        FieldConstraints = new[]
        {
            new SchemaFieldConstraint("GrpHdr", JsonValueKind.Object),
            new SchemaFieldConstraint("GrpHdr.MsgId", JsonValueKind.String),
            new SchemaFieldConstraint("CdtTrfTxInf", JsonValueKind.Object)
        },
        DomainOwner = "payments", EvidenceRetentionClass = "regulated-financial-message", DataClassification = "confidential"
    };
    public static readonly SchemaDefinition Mt103 = new()
    {
        SchemaType = "SWIFT.MT103", Version = "1.0",
        Description = "Single Customer Credit Transfer",
        RequiredFields = new[] { "SenderReference", "BeneficiaryCustomer", "Amount" },
        FieldConstraints = new[]
        {
            new SchemaFieldConstraint("SenderReference", JsonValueKind.String),
            new SchemaFieldConstraint("BeneficiaryCustomer", JsonValueKind.String),
            new SchemaFieldConstraint("Amount", JsonValueKind.Number)
        },
        DomainOwner = "payments", EvidenceRetentionClass = "regulated-financial-message", DataClassification = "confidential"
    };
    public static readonly SchemaDefinition Camt053 = new()
    {
        SchemaType = "ISO20022.camt.053", Version = "1.0",
        Description = "Bank To Customer Statement",
        RequiredFields = new[] { "GrpHdr", "Stmt" },
        FieldConstraints = new[]
        {
            new SchemaFieldConstraint("GrpHdr", JsonValueKind.Object),
            new SchemaFieldConstraint("Stmt", JsonValueKind.Object)
        },
        DomainOwner = "ledger", EvidenceRetentionClass = "regulated-statement", DataClassification = "restricted"
    };
    public static readonly SchemaDefinition Fix = new()
    {
        SchemaType = "FIX.4.4", Version = "4.4",
        Description = "Financial Information eXchange",
        RequiredFields = new[] { "MsgType", "SenderCompID", "TargetCompID" },
        FieldConstraints = new[]
        {
            new SchemaFieldConstraint("MsgType", JsonValueKind.String),
            new SchemaFieldConstraint("SenderCompID", JsonValueKind.String),
            new SchemaFieldConstraint("TargetCompID", JsonValueKind.String)
        },
        DomainOwner = "trading", EvidenceRetentionClass = "regulated-trade-message", DataClassification = "confidential"
    };
    public static readonly SchemaDefinition FpMl = new()
    {
        SchemaType = "FpML.5.12", Version = "5.12",
        Description = "Financial products Markup Language",
        RequiredFields = new[] { "trade" },
        FieldConstraints = new[] { new SchemaFieldConstraint("trade", JsonValueKind.Object) },
        DomainOwner = "trading", EvidenceRetentionClass = "regulated-trade-message", DataClassification = "confidential"
    };

    public static CanonicalSchemaRegistry Registry { get; } = new([Pacs008, Mt103, Camt053, Fix, FpMl]);
    public static IReadOnlyDictionary<string, SchemaDefinition> All => Registry.Current;
}
