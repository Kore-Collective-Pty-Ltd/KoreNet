namespace KoreNet.AzureSql.Entities.Omega;

/// <summary>
/// The sixteen certification statuses (Omega 20/20 directive §5).
/// </summary>
/// <remarks>
/// Deliberately not collapsible. <c>DEPLOYED_UNVERIFIED</c> is not
/// <c>PRODUCTION_VERIFIED</c>; <c>CERTIFICATION_PENDING</c> is not
/// <c>CERTIFIED_PRODUCTION</c>. A status is derived from evidence and recorded
/// gate outcomes, never assigned by assertion.
/// </remarks>
public static class OmegaStatus
{
    public const string NotDiscovered = "NOT_DISCOVERED";
    public const string Discovered = "DISCOVERED";
    public const string NotImplemented = "NOT_IMPLEMENTED";
    public const string PartiallyImplemented = "PARTIALLY_IMPLEMENTED";
    public const string ImplementedUnverified = "IMPLEMENTED_UNVERIFIED";
    public const string Testing = "TESTING";
    public const string RemediationRequired = "REMEDIATION_REQUIRED";
    public const string DeploymentPending = "DEPLOYMENT_PENDING";
    public const string DeployedUnverified = "DEPLOYED_UNVERIFIED";
    public const string ProductionVerified = "PRODUCTION_VERIFIED";
    public const string CertificationPending = "CERTIFICATION_PENDING";
    public const string CertifiedProduction = "CERTIFIED_PRODUCTION";
    public const string CertificationSuspended = "CERTIFICATION_SUSPENDED";
    public const string CertificationRevoked = "CERTIFICATION_REVOKED";
    public const string BlockedExternalDependency = "BLOCKED_EXTERNAL_DEPENDENCY";
    public const string Failed = "FAILED";

    public static readonly IReadOnlyList<string> All =
    [
        NotDiscovered, Discovered, NotImplemented, PartiallyImplemented,
        ImplementedUnverified, Testing, RemediationRequired, DeploymentPending,
        DeployedUnverified, ProductionVerified, CertificationPending,
        CertifiedProduction, CertificationSuspended, CertificationRevoked,
        BlockedExternalDependency, Failed,
    ];

    /// <summary>Statuses from which certification may still be reached.</summary>
    public static readonly IReadOnlyList<string> TerminalFailures =
        [CertificationRevoked, Failed];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>The sixteen certification dimensions (directive §4, C01–C16).</summary>
public static class OmegaDimension
{
    public const string ImplementationCompleteness = "C01";
    public const string SourceCodeIntegrity = "C02";
    public const string ApiIntegration = "C03";
    public const string EventIntegration = "C04";
    public const string DatabaseIntegrity = "C05";
    public const string InfrastructureReadiness = "C06";
    public const string SecurityCompliance = "C07";
    public const string IdentityAndAuthority = "C08";
    public const string FunctionalTesting = "C09";
    public const string IntegrationTesting = "C10";
    public const string PerformanceTesting = "C11";
    public const string ResilienceTesting = "C12";
    public const string ProductionDeployment = "C13";
    public const string RuntimeVerification = "C14";
    public const string OperationalReadiness = "C15";
    public const string IndependentAudit = "C16";

    public static readonly IReadOnlyList<string> All =
    [
        ImplementationCompleteness, SourceCodeIntegrity, ApiIntegration,
        EventIntegration, DatabaseIntegrity, InfrastructureReadiness,
        SecurityCompliance, IdentityAndAuthority, FunctionalTesting,
        IntegrationTesting, PerformanceTesting, ResilienceTesting,
        ProductionDeployment, RuntimeVerification, OperationalReadiness,
        IndependentAudit,
    ];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>The eight mandatory certification gates (directive §6).</summary>
/// <remarks>
/// Every gate maps to the dimensions whose evidence must pass before the gate
/// can pass. A gate with no passing dimension evidence cannot be marked passed —
/// the check constraint on the result row enforces the evidence root is present.
/// </remarks>
public static class OmegaGate
{
    public const string Implementation = "G1";
    public const string Integration = "G2";
    public const string Security = "G3";
    public const string FunctionalVerification = "G4";
    public const string ProductionDeployment = "G5";
    public const string RuntimeVerification = "G6";
    public const string IndependentAssurance = "G7";
    public const string ProductionCertification = "G8";

    public static readonly IReadOnlyList<string> All =
    [
        Implementation, Integration, Security, FunctionalVerification,
        ProductionDeployment, RuntimeVerification, IndependentAssurance,
        ProductionCertification,
    ];

    /// <summary>Dimensions each gate requires to have a PASS assessment.</summary>
    public static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> RequiredDimensions =
        new Dictionary<string, IReadOnlyList<string>>
        {
            [Implementation] = [OmegaDimension.ImplementationCompleteness, OmegaDimension.SourceCodeIntegrity],
            [Integration] = [OmegaDimension.ApiIntegration, OmegaDimension.EventIntegration, OmegaDimension.DatabaseIntegrity],
            [Security] = [OmegaDimension.SecurityCompliance, OmegaDimension.IdentityAndAuthority],
            [FunctionalVerification] = [OmegaDimension.FunctionalTesting, OmegaDimension.IntegrationTesting],
            [ProductionDeployment] = [OmegaDimension.InfrastructureReadiness, OmegaDimension.ProductionDeployment],
            [RuntimeVerification] = [OmegaDimension.PerformanceTesting, OmegaDimension.ResilienceTesting, OmegaDimension.RuntimeVerification],
            [IndependentAssurance] = [OmegaDimension.OperationalReadiness, OmegaDimension.IndependentAudit],
            // G8 is the authorised certification decision; it has no dimension of
            // its own and is satisfied only by a signed certification record.
            [ProductionCertification] = [],
        };

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Assessment and gate outcomes.</summary>
public static class OmegaOutcome
{
    public const string Pass = "PASS";
    public const string Fail = "FAIL";
    public const string NotEvaluated = "NOT_EVALUATED";
    public const string Blocked = "BLOCKED";

    public static readonly IReadOnlyList<string> All = [Pass, Fail, NotEvaluated, Blocked];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Evidence categories (directive §2.2).</summary>
public static class OmegaEvidenceType
{
    public const string SourceCode = "SOURCE_CODE";
    public const string Build = "BUILD";
    public const string TestResult = "TEST_RESULT";
    public const string SecurityScan = "SECURITY_SCAN";
    public const string DeploymentRecord = "DEPLOYMENT_RECORD";
    public const string RuntimeHealth = "RUNTIME_HEALTH";
    public const string IntegrationTest = "INTEGRATION_TEST";
    public const string FinancialControl = "FINANCIAL_CONTROL";
    public const string Reconciliation = "RECONCILIATION";
    public const string PerformanceBenchmark = "PERFORMANCE_BENCHMARK";
    public const string AuditFinding = "AUDIT_FINDING";
    public const string OperationalMonitoring = "OPERATIONAL_MONITORING";
    public const string ApprovalRecord = "APPROVAL_RECORD";

    public static readonly IReadOnlyList<string> All =
    [
        SourceCode, Build, TestResult, SecurityScan, DeploymentRecord,
        RuntimeHealth, IntegrationTest, FinancialControl, Reconciliation,
        PerformanceBenchmark, AuditFinding, OperationalMonitoring,
        ApprovalRecord,
    ];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Drift signal types (directive §8). Any critical signal suspends.</summary>
public static class OmegaDriftType
{
    public const string SourceChange = "SOURCE_CHANGE";
    public const string DeploymentChange = "DEPLOYMENT_CHANGE";
    public const string ConfigurationDrift = "CONFIGURATION_DRIFT";
    public const string SecurityVulnerability = "SECURITY_VULNERABILITY";
    public const string CertificateExpiry = "CERTIFICATE_EXPIRY";
    public const string SecretRotation = "SECRET_ROTATION";
    public const string ApiContractChange = "API_CONTRACT_CHANGE";
    public const string EventSchemaChange = "EVENT_SCHEMA_CHANGE";
    public const string DatabaseMigration = "DATABASE_MIGRATION";
    public const string DependencyFailure = "DEPENDENCY_FAILURE";
    public const string RuntimeFailure = "RUNTIME_FAILURE";
    public const string PerformanceDegradation = "PERFORMANCE_DEGRADATION";
    public const string AuditControlFailure = "AUDIT_CONTROL_FAILURE";
    public const string MissingFinancialEvidence = "MISSING_FINANCIAL_EVIDENCE";
    public const string InstitutionalPermissionChange = "INSTITUTIONAL_PERMISSION_CHANGE";
    public const string EvidenceExpiry = "EVIDENCE_EXPIRY";

    public static readonly IReadOnlyList<string> All =
    [
        SourceChange, DeploymentChange, ConfigurationDrift, SecurityVulnerability,
        CertificateExpiry, SecretRotation, ApiContractChange, EventSchemaChange,
        DatabaseMigration, DependencyFailure, RuntimeFailure,
        PerformanceDegradation, AuditControlFailure, MissingFinancialEvidence,
        InstitutionalPermissionChange, EvidenceExpiry,
    ];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>What the registered capability is (directive §13 — reusable beyond the 20).</summary>
public static class OmegaScope
{
    public const string Omega = "OMEGA";
    public const string Abif = "ABIF";
    public const string Service = "SERVICE";

    public static readonly IReadOnlyList<string> All = [Omega, Abif, Service];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Certification decisions recorded on the ledger.</summary>
public static class OmegaDecision
{
    public const string Certified = "CERTIFIED";
    public const string Rejected = "REJECTED";
    public const string Suspended = "SUSPENDED";
    public const string Revoked = "REVOKED";

    public static readonly IReadOnlyList<string> All = [Certified, Rejected, Suspended, Revoked];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}

/// <summary>Remediation work-item states (directive §7).</summary>
public static class OmegaWorkItemStatus
{
    public const string Open = "OPEN";
    public const string InProgress = "IN_PROGRESS";
    public const string UnderReview = "UNDER_REVIEW";
    public const string Deployed = "DEPLOYED";
    public const string Verified = "VERIFIED";
    public const string Closed = "CLOSED";

    public static readonly IReadOnlyList<string> All =
        [Open, InProgress, UnderReview, Deployed, Verified, Closed];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}
