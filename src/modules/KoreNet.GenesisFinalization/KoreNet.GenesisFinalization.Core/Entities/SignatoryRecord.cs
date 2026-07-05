using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Signatory authority record.
/// Persisted in signatories schema.
/// </summary>
public sealed class SignatoryRecord : BaseEntity
{
    public Guid InstitutionId { get; private set; }
    public string FullName { get; private set; } = string.Empty;
    public string Role { get; private set; } = string.Empty;
    public bool IsSoleSignatory { get; private set; }
    public bool IsActive { get; private set; }
    public DateTime? ExpiresAt { get; private set; }
    public string? MandateDocumentRef { get; private set; }
    public string? SpecimenSignatureRef { get; private set; }
    public string? AuthorityScopesJson { get; private set; }

    private SignatoryRecord() { }

    public static SignatoryRecord Create(
        Guid tenantId,
        Guid institutionId,
        string fullName,
        string role,
        bool isSoleSignatory,
        AuthorityScope[] authorityScopes,
        string actor = "genesis-engine")
    {
        var record = new SignatoryRecord
        {
            InstitutionId = institutionId,
            FullName = fullName,
            Role = role,
            IsSoleSignatory = isSoleSignatory,
            IsActive = true,
            AuthorityScopesJson = System.Text.Json.JsonSerializer.Serialize(
                authorityScopes.Select(s => s.ToString()).ToArray())
        };
        record.SetTenant(tenantId);
        record.SetAudit(actor);
        return record;
    }

    public void SetMandate(string mandateRef, string actor = "genesis-engine")
    {
        MandateDocumentRef = mandateRef;
        SetAudit(actor);
    }

    public void SetSpecimenSignature(string signatureRef, string actor = "genesis-engine")
    {
        SpecimenSignatureRef = signatureRef;
        SetAudit(actor);
    }
}
