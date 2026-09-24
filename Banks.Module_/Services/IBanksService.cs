using Common.Fabric.Audit;
using Common.Fabric.Logging;

namespace Banks.Module.Services;

public interface IBanksService
{
    Task<BankRegistrationResult> RegisterBankAsync(RegisterBankRequest request, CancellationToken ct = default);
    Task<BankRegistrationResult> UpdateBankAsync(string bankId, UpdateBankRequest request, CancellationToken ct = default);
    Task<BankRegistrationResult> DeactivateBankAsync(string bankId, string reason, string lickSignature, CancellationToken ct = default);
    Task<BankEntity?> GetBankAsync(string bankId, CancellationToken ct = default);
    Task<BankEntity?> GetBankByBicAsync(string bic, CancellationToken ct = default);
    Task<List<BankEntity>> QueryBanksAsync(BankQuery query, CancellationToken ct = default);
    Task<CorrespondentResult> RegisterCorrespondentAsync(CorrespondentRequest request, CancellationToken ct = default);
    Task<List<CorrespondentEntity>> GetCorrespondentsAsync(string bankId, CancellationToken ct = default);
    Task<BankOnboardingResult> OnboardBankAsync(BankOnboardingRequest request, CancellationToken ct = default);
    Task<BankComplianceResult> RunComplianceCheckAsync(string bankId, string lickSignature, CancellationToken ct = default);
    Task<BankRailsResult> GetSupportedRailsAsync(string bankId, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record RegisterBankRequest(string BankName, string BIC, string LEI, string Country, string Jurisdiction, string BankType, string SettlementCurrency, Dictionary<string, string>? RailsConfig, Dictionary<string, string>? Metadata, string LickSignature);
public record UpdateBankRequest(string? BankName, string? Status, Dictionary<string, string>? RailsConfig, Dictionary<string, string>? Metadata, string LickSignature);
public record BankQuery(string? Country, string? BankType, string? Status, int Limit = 100);
public record CorrespondentRequest(string BankId, string CorrespondentBankId, string RelationshipType, string Currency, string SwiftChannel, string LickSignature);
public record BankOnboardingRequest(string BankName, string BIC, string LEI, string Country, string Jurisdiction, string BankType, string PrimaryContact, string ComplianceOfficer, List<string> SupportedRails, string LickSignature);
public record BankComplianceResult(bool Success, string BankId, string ComplianceStatus, string? SanctionsCheck, string? AmlCheck, string? PepCheck, DateTime CheckedAt, string? Error);
public record BankRailsResult(bool Success, string BankId, List<string> SupportedRails, Dictionary<string, string> RailsConfig, string? Error);
public record BankRegistrationResult(bool Success, string BankId, string Status, string? LickSignature, DateTime Timestamp, string? Error);
public record BankOnboardingResult(bool Success, string BankId, string OnboardingStatus, string? ComplianceStatus, DateTime Timestamp, string? Error);
public record CorrespondentResult(bool Success, string RelationshipId, string BankId, string CorrespondentBankId, string Status, DateTime Timestamp, string? Error);
public record BankEntity(string BankId, string BankName, string BIC, string LEI, string Country, string Jurisdiction, string BankType, string SettlementCurrency, string Status, List<string> SupportedRails, DateTime CreatedAt, DateTime? UpdatedAt);
public record CorrespondentEntity(string RelationshipId, string BankId, string CorrespondentBankId, string RelationshipType, string Currency, string SwiftChannel, string Status, DateTime CreatedAt);
