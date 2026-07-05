using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.PostGenesisVerification.Core.Entities;

/// <summary>
/// Individual check within a verification section.
/// Persisted in verification_checks schema.
/// </summary>
public sealed class VerificationCheckEntry : BaseEntity
{
    public Guid RunId { get; private set; }
    public VerificationSection Section { get; private set; }
    public string CheckName { get; private set; } = string.Empty;
    public string CheckDescription { get; private set; } = string.Empty;
    public CheckResult Result { get; private set; }
    public FindingSeverity? Severity { get; private set; }
    public string? ExpectedValue { get; private set; }
    public string? ActualValue { get; private set; }
    public string? FindingMessage { get; private set; }
    public string? DetailJson { get; private set; }

    private VerificationCheckEntry() { }

    public static VerificationCheckEntry Create(
        Guid tenantId,
        Guid runId,
        VerificationSection section,
        string checkName,
        string checkDescription,
        CheckResult result,
        string? expectedValue = null,
        string? actualValue = null,
        string? findingMessage = null,
        FindingSeverity? severity = null,
        string? detailJson = null,
        string actor = "verification-engine")
    {
        var entry = new VerificationCheckEntry
        {
            RunId = runId,
            Section = section,
            CheckName = checkName,
            CheckDescription = checkDescription,
            Result = result,
            ExpectedValue = expectedValue,
            ActualValue = actualValue,
            FindingMessage = findingMessage,
            Severity = severity,
            DetailJson = detailJson
        };
        entry.SetTenant(tenantId);
        entry.SetAudit(actor);
        return entry;
    }
}
