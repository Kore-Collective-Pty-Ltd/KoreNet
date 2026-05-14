namespace KorePassport.Module.Services;

/// <summary>
/// Sovereign passport validation — identity verification, biometrics, and
/// cross-border credential attestation for all KoreNet participants.
/// </summary>
public interface IPassportValidationService
{
    // Identity Verification
    Task<PassportValidationResultDto> ValidatePassportAsync(ValidatePassportRequestDto request, CancellationToken cancellationToken = default);
    Task<PassportValidationResultDto> ValidateNationalIdAsync(ValidateNationalIdRequestDto request, CancellationToken cancellationToken = default);
    Task<PassportValidationResultDto> ValidateTaxIdAsync(string taxId, string countryCode, string koreId, CancellationToken cancellationToken = default);
    Task<PassportValidationResultDto> ValidateCorporateEntityAsync(ValidateCorporateRequestDto request, CancellationToken cancellationToken = default);

    // Biometric Verification
    Task<BiometricResultDto> VerifyFacialBiometricAsync(string koreId, byte[] facialData, CancellationToken cancellationToken = default);
    Task<BiometricResultDto> VerifyFingerprintAsync(string koreId, byte[] fingerprintData, CancellationToken cancellationToken = default);
    Task<BiometricResultDto> VerifyLivenessAsync(string koreId, byte[] livenessChallenge, CancellationToken cancellationToken = default);

    // KorePassport Lifecycle
    Task<KorePassportDto> IssueKorePassportAsync(IssueKorePassportRequestDto request, CancellationToken cancellationToken = default);
    Task<KorePassportDto> GetKorePassportAsync(string koreId, CancellationToken cancellationToken = default);
    Task<KorePassportDto> RenewKorePassportAsync(string koreId, string[] authorizedSigners, CancellationToken cancellationToken = default);
    Task<KorePassportDto> RevokeKorePassportAsync(string koreId, string reason, string[] authorizedSigners, CancellationToken cancellationToken = default);

    // Cross-Border Attestation
    Task<AttestationResultDto> AttestIdentityAsync(string koreId, string targetJurisdiction, string attestingAuthorityId, CancellationToken cancellationToken = default);
    Task<AttestationResultDto> VerifyAttestationAsync(string attestationId, string requestingJurisdiction, CancellationToken cancellationToken = default);

    // Trust Score
    Task<TrustScoreDto> GetTrustScoreAsync(string koreId, CancellationToken cancellationToken = default);
    Task<TrustScoreDto> RecalculateTrustScoreAsync(string koreId, CancellationToken cancellationToken = default);
}

/// <summary>
/// Regulatory gateway compliance services — multi-jurisdictional validation,
/// SARB, FSCA, CBN, EU DORA, MAS, and FATF rule enforcement.
/// </summary>
public interface IRegulatoryComplianceService
{
    Task<RegulatoryCheckResultDto> CheckPsd2ComplianceAsync(string entityId, string operation, Dictionary<string, object> context, CancellationToken cancellationToken = default);
    Task<RegulatoryCheckResultDto> CheckSarbComplianceAsync(string entityId, string operation, decimal amount, string currency, CancellationToken cancellationToken = default);
    Task<RegulatoryCheckResultDto> CheckFscaComplianceAsync(string entityId, string productType, Dictionary<string, object> context, CancellationToken cancellationToken = default);
    Task<RegulatoryCheckResultDto> CheckDoraComplianceAsync(string entityId, string operationType, CancellationToken cancellationToken = default);
    Task<RegulatoryCheckResultDto> CheckFatfComplianceAsync(string entityId, string transactionType, decimal amount, string currency, string destCountry, CancellationToken cancellationToken = default);
    Task<RegulatoryFilingResultDto> SubmitRegulatoryFilingAsync(RegulatoryFilingRequestDto request, CancellationToken cancellationToken = default);
    Task<RegulatoryStatusDto> GetRegulatoryStatusAsync(string entityId, string[] jurisdictions, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record ValidatePassportRequestDto(string KoreId, string PassportNumber, string IssuingCountry, string Surname, string GivenNames, DateTime DateOfBirth, DateTime ExpiryDate, string? MrzLine1, string? MrzLine2);
public record ValidateNationalIdRequestDto(string KoreId, string IdNumber, string CountryCode, string IdType, Dictionary<string, string> AdditionalFields);
public record ValidateCorporateRequestDto(string KoreId, string RegistrationNumber, string CountryCode, string LegalName, string EntityType, DateTime? IncorporationDate);
public record IssueKorePassportRequestDto(string KoreId, string IdentityVerificationId, string BiometricVerificationId, string IssuingAuthorityId, string[] Jurisdictions, int ValidityDays, Dictionary<string, string> Attributes);

public record PassportValidationResultDto(bool IsValid, string ValidationId, string KoreId, string Status, string[] PassedChecks, string[] FailedChecks, string? InvalidReason, DateTime ValidatedAt);
public record BiometricResultDto(bool IsVerified, string BiometricId, string KoreId, double ConfidenceScore, string Status, DateTime VerifiedAt);
public record KorePassportDto(string PassportId, string KoreId, string Status, string[] Jurisdictions, DateTime IssuedAt, DateTime ExpiresAt, string LickSignature, Dictionary<string, string> Attributes);
public record AttestationResultDto(bool IsAttested, string AttestationId, string KoreId, string Jurisdiction, string AttestingAuthorityId, DateTime IssuedAt, DateTime ExpiresAt);
public record TrustScoreDto(string KoreId, int Score, string Band, string[] ScoreFactors, DateTime CalculatedAt, DateTime ValidUntil);
public record RegulatoryCheckResultDto(bool IsCompliant, string CheckId, string Jurisdiction, string RuleSet, string[] PassedRules, string[] FailedRules, string[] RequiredActions, DateTime CheckedAt);
public record RegulatoryFilingRequestDto(string EntityId, string FilingType, string Jurisdiction, string RegulatoryBody, Dictionary<string, object> FilingData, DateTime FilingDeadline);
public record RegulatoryFilingResultDto(bool Success, string FilingId, string ReferenceNumber, string Status, string? RejectionReason, DateTime SubmittedAt);
public record RegulatoryStatusDto(string EntityId, Dictionary<string, string> StatusByJurisdiction, string[] PendingActions, string[] ExpiringCertifications, DateTime AsOf);
