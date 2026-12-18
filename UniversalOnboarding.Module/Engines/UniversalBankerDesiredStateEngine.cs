namespace UniversalOnboarding.Module.Engines;

public sealed record BankerDesiredPermission(BankerOperation Operation, DateTime StartsAt, DateTime ExpiresAt,
    string MandateEvidenceRef);
public sealed record BankerPermissionDrift(BankerOperation Operation, string Reason, string Severity);

public sealed class UniversalBankerDesiredStateEngine
{
    public IReadOnlyList<BankerPermissionDrift> Compare(IReadOnlyList<BankerDesiredPermission> desired,
        IReadOnlyList<BankerOperation> observed, DateTime now)
    {
        if (now.Kind != DateTimeKind.Utc) throw new ArgumentException("UTC observation time is required.", nameof(now));
        var findings = new List<BankerPermissionDrift>();
        foreach (var actual in observed.Distinct())
        {
            var approved = desired.Any(permission =>
                permission.StartsAt.Kind == DateTimeKind.Utc && permission.ExpiresAt.Kind == DateTimeKind.Utc &&
                permission.StartsAt <= now && now < permission.ExpiresAt &&
                !string.IsNullOrWhiteSpace(permission.MandateEvidenceRef) && actual.Value >= 0 &&
                actual.TenantId == permission.Operation.TenantId && actual.KoreId == permission.Operation.KoreId &&
                actual.InstitutionRef == permission.Operation.InstitutionRef && actual.Jurisdiction == permission.Operation.Jurisdiction &&
                actual.Role == permission.Operation.Role && actual.System == permission.Operation.System &&
                actual.Action == permission.Operation.Action && actual.Environment == permission.Operation.Environment &&
                actual.AccessMode == permission.Operation.AccessMode && actual.MissionId == permission.Operation.MissionId &&
                actual.Currency == permission.Operation.Currency && actual.Value <= permission.Operation.Value);
            if (!approved) findings.Add(new BankerPermissionDrift(actual, "ACTUAL_PERMISSION_EXCEEDS_APPROVED_MANDATE", "critical"));
        }
        return findings;
    }
}