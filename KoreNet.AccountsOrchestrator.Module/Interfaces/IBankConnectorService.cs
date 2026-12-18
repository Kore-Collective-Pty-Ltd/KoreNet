using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface IBankConnectorService
{
    Task<BankConnectorCredentials> GetCredentialsAsync(string bankName, CancellationToken cancellationToken = default);
    Task<string> GetAccessTokenAsync(string bankName, CancellationToken cancellationToken = default);
    Task<CapabilityProofArtifact> ProbeCapabilitiesAsync(string bankName, CancellationToken cancellationToken = default);
    Task<ProfileLinkReport> LinkProfileAsync(string bankName, CancellationToken cancellationToken = default);
    Task<List<ExistingAccount>> DiscoverAccountsAsync(string bankName, CancellationToken cancellationToken = default);
    Task<BankConfirmation?> FetchStatementsAsync(string bankName, string accountNumber, DateTime fromDate, DateTime toDate, CancellationToken cancellationToken = default);
    Task<string?> SubmitAccountOpeningRequestAsync(string bankName, AccountOpeningRequest request, CancellationToken cancellationToken = default);
    Task<string?> SubmitBeneficiaryAsync(string bankName, BeneficiarySchedule beneficiary, CancellationToken cancellationToken = default);
    Task<bool> ValidateConnectorAsync(string bankName, CancellationToken cancellationToken = default);
}

public interface IBankConnectorFactory
{
    IBankConnector CreateConnector(BankConnectorConfig config);
    Task<IBankConnector> CreateConnectorWithCredentialsAsync(string bankName, CancellationToken cancellationToken = default);
}

public interface IBankConnector
{
    string BankName { get; }
    string BIC { get; }
    Task<bool> AuthenticateAsync(CancellationToken cancellationToken = default);
    Task<IntrospectionResult> IntrospectAsync(CancellationToken cancellationToken = default);
    Task<List<ExistingAccount>> GetAccountsAsync(CancellationToken cancellationToken = default);
    Task<MT940Statement?> GetMT940StatementAsync(string accountNumber, DateTime fromDate, DateTime toDate, CancellationToken cancellationToken = default);
    Task<MT950Statement?> GetMT950StatementAsync(string accountNumber, DateTime fromDate, DateTime toDate, CancellationToken cancellationToken = default);
    Task<Camt053Document?> GetCamt053StatementAsync(string accountNumber, DateTime fromDate, DateTime toDate, CancellationToken cancellationToken = default);
    Task<Camt054Document?> GetCamt054NotificationAsync(string accountNumber, DateTime fromDate, DateTime toDate, CancellationToken cancellationToken = default);
    Task<string?> SubmitRequestAsync(string endpoint, object request, CancellationToken cancellationToken = default);
}
