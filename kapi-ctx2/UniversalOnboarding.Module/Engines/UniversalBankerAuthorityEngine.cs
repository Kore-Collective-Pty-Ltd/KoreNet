using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Engines;

public sealed record BankerOperation(
    string TenantId, string KoreId, string InstitutionRef, string Jurisdiction,
    string Role, string System, string Action, string Environment, string AccessMode,
    string Endorsement, int MinimumProficiency, decimal Value, string Currency,
    string CorrelationId, Guid? MissionId = null);

public sealed record BankerControlDecision(
    BankerOperation Operation, DateTime ExpiresAt,
    bool Rbac, bool Abac, bool TransactionPolicy, bool SegregationOfDuties,
    bool EnvironmentPermission, bool RequiredApproval, string ConflictStatus,
    string EvidenceRef);

public sealed record BankerAuthoritySnapshot(
    UniversalBankerCredential? Credential, UniversalBankerLicence? Licence,
    UniversalBankerCompetency? Competency, UniversalBankerMandate? Mandate,
    IReadOnlyList<UniversalBankerMandateScope> Scopes,
    UniversalBankerInstitutionAcceptance? Acceptance, UniversalBankerMission? Mission);

public sealed record BankerAuthorityDecision(bool Allowed, IReadOnlyList<string> Denials, string CorrelationId);

public sealed class UniversalBankerAuthorityEngine
{
    public BankerAuthorityDecision Evaluate(BankerOperation operation, BankerAuthoritySnapshot snapshot,
        BankerControlDecision? controls, DateTime now)
    {
        var denials = new List<string>();
        var credential = snapshot.Credential;
        var licence = snapshot.Licence;
        var mandate = snapshot.Mandate;
        var competency = snapshot.Competency;
        if (now.Kind != DateTimeKind.Utc || operation.Value < 0 || operation.MinimumProficiency is < 1 or > 6 ||
            new[] { operation.TenantId, operation.KoreId, operation.InstitutionRef, operation.Jurisdiction,
                operation.Role, operation.System, operation.Action, operation.Environment,
                operation.Endorsement, operation.Currency, operation.CorrelationId }.Any(string.IsNullOrWhiteSpace) ||
            operation.AccessMode is not ("Read" or "Write")) denials.Add("INVALID_OPERATION");

        if (credential is null || credential.TenantId != operation.TenantId || credential.KoreId != operation.KoreId ||
            credential.Designation is not ("KCUB" or "IKUB" or "KCUB-TL") || credential.Status != "Certified" ||
            !Current(credential.ValidFrom, credential.ExpiresAt, now) || string.IsNullOrWhiteSpace(credential.AssessmentEvidenceRef))
            denials.Add("CERTIFICATION_REQUIRED");
        if (licence is null || licence.TenantId != operation.TenantId || licence.KoreId != operation.KoreId ||
            licence.Status != "Active" || !Current(licence.ValidFrom, licence.ExpiresAt, now) ||
            string.IsNullOrWhiteSpace(licence.RevalidationEvidenceRef)) denials.Add("ACTIVE_LICENCE_REQUIRED");
        if (competency is null || credential is null || competency.CredentialId != credential.Id ||
            competency.Endorsement != operation.Endorsement || competency.Proficiency < operation.MinimumProficiency ||
            competency.Proficiency > 6 || !Current(competency.ValidatedAt, competency.ExpiresAt, now) ||
            string.IsNullOrWhiteSpace(competency.EvidenceRef)) denials.Add("CURRENT_ENDORSEMENT_REQUIRED");
        if (mandate is null || mandate.TenantId != operation.TenantId || mandate.KoreId != operation.KoreId ||
            mandate.InstitutionRef != operation.InstitutionRef || mandate.Jurisdiction != operation.Jurisdiction ||
            mandate.Role != operation.Role || mandate.Status != "Active" ||
            !Current(mandate.StartsAt, mandate.ExpiresAt, now) || mandate.MissionId != operation.MissionId ||
            string.IsNullOrWhiteSpace(mandate.ApprovalEvidenceRef)) denials.Add("INSTITUTION_MANDATE_REQUIRED");

        var scopes = snapshot.Scopes.Where(scope => mandate is not null && scope.MandateId == mandate.Id &&
            scope.System == operation.System && scope.Action == operation.Action &&
            scope.Environment == operation.Environment && scope.AccessMode == operation.AccessMode).ToArray();
        if (scopes.Any(scope => scope.Prohibited)) denials.Add("ACTION_PROHIBITED");
        if (!scopes.Any(scope => !scope.Prohibited && scope.Currency == operation.Currency &&
            scope.FinancialLimit >= operation.Value)) denials.Add("MANDATE_SCOPE_OR_LIMIT_EXCEEDED");

        if (credential?.Designation is "IKUB" or "KCUB-TL")
        {
            var acceptance = snapshot.Acceptance;
            if (acceptance is null || acceptance.TenantId != operation.TenantId || acceptance.KoreId != operation.KoreId ||
                acceptance.InstitutionRef != operation.InstitutionRef || acceptance.Status is not ("Approved" or "Temporary") ||
                !Current(acceptance.StartsAt, acceptance.ExpiresAt, now) || string.IsNullOrWhiteSpace(acceptance.ApprovalEvidenceRef))
                denials.Add("INSTITUTION_ACCEPTANCE_REQUIRED");
            if (operation.MissionId is null) denials.Add("MISSION_REQUIRED_FOR_CROSS_BANK_OPERATION");
        }
        if (operation.MissionId is not null)
        {
            var mission = snapshot.Mission;
            if (mission is null || mission.Id != operation.MissionId || mission.TenantId != operation.TenantId ||
                mission.State is not ("Active" or "Contained" or "Recovery" or "Monitoring") ||
                !Current(mission.StartsAt, mission.ExpiresAt, now) || string.IsNullOrWhiteSpace(mission.ApprovalEvidenceRef))
                denials.Add("ACTIVE_MISSION_REQUIRED");
        }
        if (controls is null || controls.Operation != operation || controls.ExpiresAt.Kind != DateTimeKind.Utc ||
            controls.ExpiresAt <= now || string.IsNullOrWhiteSpace(controls.EvidenceRef))
            denials.Add("FRESH_BOUND_CONTROL_DECISION_REQUIRED");
        else
        {
            if (!controls.Rbac) denials.Add("RBAC_DENIED");
            if (!controls.Abac) denials.Add("ABAC_DENIED");
            if (!controls.TransactionPolicy) denials.Add("TRANSACTION_POLICY_DENIED");
            if (!controls.SegregationOfDuties) denials.Add("SOD_DENIED");
            if (!controls.EnvironmentPermission) denials.Add("ENVIRONMENT_DENIED");
            if (!controls.RequiredApproval) denials.Add("APPROVAL_REQUIRED");
            if (controls.ConflictStatus != "CLEAR") denials.Add("CONFLICT_NOT_CLEARED");
        }
        return new BankerAuthorityDecision(denials.Count == 0, denials, operation.CorrelationId);
    }

    private static bool Current(DateTime start, DateTime end, DateTime now) =>
        start.Kind == DateTimeKind.Utc && end.Kind == DateTimeKind.Utc && start <= now && now < end;
}