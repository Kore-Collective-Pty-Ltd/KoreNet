using KoreNet.Persistence.SqlServer.Abstractions;

namespace KoreNet.VisibilityEngine.SA.Core.Entities;

/// <summary>
/// Audit-anchored record of a single PASA node-desk crossing check.
/// Each attempt is persisted (not just the success result) so that the
/// crossing can be proved or disproved later — critical for compliance.
/// </summary>
public sealed class PasaNodeDeskCrossing : AppendOnlyEntity
{
    public string Uetr { get; private set; } = default!;
    public string NodeDeskId { get; private set; } = default!;
    public bool Crossed { get; private set; }
    public DateTime CheckedAt { get; private set; }
    public string RawResponseJson { get; private set; } = "{}";
    public string? PasaReference { get; private set; }

    private PasaNodeDeskCrossing() { }

    public static PasaNodeDeskCrossing Create(
        Guid tenantId, string uetr, string nodeDeskId, bool crossed,
        string rawResponseJson, string? pasaReference, string actor = "system")
    {
        if (string.IsNullOrWhiteSpace(uetr))       throw new ArgumentException("UETR required", nameof(uetr));
        if (string.IsNullOrWhiteSpace(nodeDeskId)) throw new ArgumentException("NodeDeskId required", nameof(nodeDeskId));

        var c = new PasaNodeDeskCrossing
        {
            Uetr = uetr,
            NodeDeskId = nodeDeskId,
            Crossed = crossed,
            CheckedAt = DateTime.UtcNow,
            RawResponseJson = rawResponseJson,
            PasaReference = pasaReference
        };
        c.SetTenant(tenantId);
        c.SetCreatedBy(actor);
        return c;
    }
}
