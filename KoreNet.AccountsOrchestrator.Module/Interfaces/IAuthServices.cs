using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface ILickSigningService
{
    Task<string> SignAsync(string payload, CancellationToken cancellationToken = default);
    Task<bool> VerifyAsync(string payload, string signature, CancellationToken cancellationToken = default);
    Task<string> SignBankPackageAsync(BankPackage package, CancellationToken cancellationToken = default);
    Task<string> SignFacilityRequestAsync(CreditFacilityRequest request, CancellationToken cancellationToken = default);
    Task<string> SignDeltaAsync(Delta delta, CancellationToken cancellationToken = default);
    Task<(string signature, long timestamp)> GenerateLickHeadersAsync(string body, CancellationToken cancellationToken = default);
}

public interface IHumanAckService
{
    Task<bool> RequestAckAsync(BankCase bankCase, string reason, CancellationToken cancellationToken = default);
    Task<bool> CheckAckStatusAsync(string bankCaseId, CancellationToken cancellationToken = default);
    Task<bool> SubmitAckAsync(string bankCaseId, string acknowledgedBy, CancellationToken cancellationToken = default);
    Task<bool> IsAckRequiredAsync(BankCase bankCase, BankCasePhase phase, CancellationToken cancellationToken = default);
    Task<List<PendingAck>> GetPendingAcksAsync(CancellationToken cancellationToken = default);
}

public class PendingAck
{
    public string BankCaseId { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public BankCasePhase Phase { get; set; }
    public DateTime RequestedAt { get; set; }
}

public interface IKycGatingService
{
    Task<bool> ValidateKycForSubmissionAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<List<string>> GetPendingKycSignatoriesAsync(BankCase bankCase, CancellationToken cancellationToken = default);
    Task<bool> CanProceedWithPhaseAsync(BankCase bankCase, BankCasePhase phase, CancellationToken cancellationToken = default);
    Task UpdateKycStatusAsync(string personOrEntity, KycStatus status, CancellationToken cancellationToken = default);
    Task UpdatePersonKycStatusAsync(string person, KycStatus status, CancellationToken cancellationToken = default);
    Task<KycStatus> GetPersonKycStatusAsync(string person, CancellationToken cancellationToken = default);
}

public interface IAuthorityModelService
{
    AuthorityModel GetAuthorityModel();
    Task<bool> ValidateQuorumAsync(string entity, List<string> signatories, CancellationToken cancellationToken = default);
    Task<List<string>> GetRequiredSignatoriesAsync(string entity, CancellationToken cancellationToken = default);
    Task<bool> IsOperatingEntityAsync(string entityName, CancellationToken cancellationToken = default);
    Task<bool> CanHoldBankAccountsAsync(string entityName, CancellationToken cancellationToken = default);
}
