using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Compliance.SA.Core.Entities;

public sealed class ComplianceBasis : AppendOnlyEntity
{
    public Guid FlagId { get; private set; }
    public string LawfulBasis { get; private set; } = string.Empty;
    public string Owner { get; private set; } = string.Empty;
    public int SlaMinutes { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";

    private ComplianceBasis() { }

    public static ComplianceBasis Create(
        Guid tenantId, Guid flagId, string lawfulBasis,
        string owner, int slaMinutes, string evidenceJson, string actor = "system")
    {
        var basis = new ComplianceBasis
        {
            FlagId = flagId,
            LawfulBasis = lawfulBasis,
            Owner = owner,
            SlaMinutes = slaMinutes,
            EvidenceJson = evidenceJson
        };
        basis.SetTenant(tenantId);
        basis.SetCreatedBy(actor);
        return basis;
    }
}
