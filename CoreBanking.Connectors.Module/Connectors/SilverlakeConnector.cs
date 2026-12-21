using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace CoreBanking.Connectors.Module.Connectors;

public class SilverlakeConnector : CoreBankingConnectorBase
{
    public override string ConnectorId => "SILVERLAKE_SYMMETRI";
    public override string SystemName => "Silverlake Symmetri Core Banking";
    private readonly string _gatewayUrl;

    public SilverlakeConnector(
        ILogger<SilverlakeConnector> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
        : base(logger, auditTrail, lickSigner, httpClient)
    {
        _gatewayUrl = config["CoreBanking:Silverlake:GatewayUrl"]
            ?? Environment.GetEnvironmentVariable("SILVERLAKE_GATEWAY_URL")
            ?? throw new InvalidOperationException("SILVERLAKE_GATEWAY_URL not configured");
    }

    protected override async Task<ConnectorHealthResult> CheckHealthCoreAsync(CancellationToken ct)
    {
        var relativePathAndQuery = $"health";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        return new ConnectorHealthResult(response.IsSuccessStatusCode,
            ConnectorId, SystemName, response.IsSuccessStatusCode ? "Healthy" : $"HTTP {response.StatusCode}", DateTime.UtcNow);
    }

    protected override async Task<AccountDiscoveryResult> DiscoverAccountsCoreAsync(
        AccountDiscoveryRequest request, CancellationToken ct)
    {
        var queryParams = $"?institutionId={Uri.EscapeDataString(request.InstitutionId)}";
        if (!string.IsNullOrEmpty(request.AccountType))
            queryParams += $"&filter={Uri.EscapeDataString(request.AccountType)}";

        var relativePathAndQuery = $"api/v1/accounts/discover{queryParams}";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        response.EnsureSuccessStatusCode();
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
        {
            if (content.Trim() == "null")
                return new AccountDiscoveryResult(false, new List<DiscoveredAccount>(), 0,
                    ErrorMessage: "Account discovery response was null; expected an array.");
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        }
        var accounts = JsonSerializer.Deserialize<List<DiscoveredAccount>>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        if (accounts is null)
            return new AccountDiscoveryResult(false, new List<DiscoveredAccount>(), 0,
                ErrorMessage: "Account discovery response was null; expected an array.");
        return new AccountDiscoveryResult(true, accounts, accounts.Count);
    }

    protected override async Task<LedgerStateResult> QueryLedgerStateCoreAsync(
        LedgerStateRequest request, CancellationToken ct)
    {
        var asOf = request.AsOfDate?.ToString("yyyy-MM-dd") ?? DateTime.UtcNow.ToString("yyyy-MM-dd");
        var relativePathAndQuery = $"api/v1/accounts/{Uri.EscapeDataString(request.AccountId)}/balance?asOfDate={asOf}";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        response.EnsureSuccessStatusCode();
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        return JsonSerializer.Deserialize<LedgerStateResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true })
            ?? new LedgerStateResult(false, request.AccountId, 0, 0, null, null, request.Currency ?? "ZAR", DateTime.UtcNow, DateTime.UtcNow);
    }

    protected override async Task<TransactionRetrievalResult> RetrieveTransactionsCoreAsync(
        TransactionRetrievalRequest request, CancellationToken ct)
    {
        var queryParams = $"?from={request.FromDate:yyyy-MM-dd}&to={request.ToDate:yyyy-MM-dd}";
        if (request.MaxResults > 0) queryParams += $"&limit={request.MaxResults}";
        var relativePathAndQuery = $"api/v1/accounts/{Uri.EscapeDataString(request.AccountId)}/transactions{queryParams}";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        response.EnsureSuccessStatusCode();
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
        {
            if (content.Trim() == "null")
                return new TransactionRetrievalResult(false, new List<CoreBankingTransaction>(), 0,
                    ErrorMessage: "Transaction response was null; expected an array.");
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        }
        var transactions = JsonSerializer.Deserialize<List<CoreBankingTransaction>>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        if (transactions is null)
            return new TransactionRetrievalResult(false, new List<CoreBankingTransaction>(), 0,
                ErrorMessage: "Transaction response was null; expected an array.");
        return new TransactionRetrievalResult(true, transactions, transactions.Count);
    }

    protected override async Task<PostingStatusResult> QueryPostingStatusCoreAsync(
        PostingStatusRequest request, CancellationToken ct)
    {
        var relativePathAndQuery = $"api/v1/transactions/{Uri.EscapeDataString(request.TransactionId)}/status";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        response.EnsureSuccessStatusCode();
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        var result = JsonSerializer.Deserialize<PostingStatusResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new PostingStatusResult(false, request.TransactionId, PostingStates.UNKNOWN,
            null, null, null, null, null, "Failed to parse response");
    }

    protected override async Task<ArtifactRetrievalResult> RetrieveArtifactsCoreAsync(
        ArtifactRetrievalRequest request, CancellationToken ct)
    {
        var relativePathAndQuery = $"api/v1/transactions/{Uri.EscapeDataString(request.TransactionId)}/artifacts";
        if (!string.IsNullOrEmpty(request.ArtifactType)) relativePathAndQuery += $"?type={Uri.EscapeDataString(request.ArtifactType)}";

        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        if (!response.IsSuccessStatusCode)
            return new ArtifactRetrievalResult(false, new List<BankingArtifact>(),
                $"{SystemName} returned HTTP {response.StatusCode}");

        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
        {
            if (content.Trim() == "null")
                return new ArtifactRetrievalResult(false, new List<BankingArtifact>(),
                    "Artifact response was null; expected an array.");
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        }
        var artifacts = JsonSerializer.Deserialize<List<BankingArtifact>>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        if (artifacts is null)
            return new ArtifactRetrievalResult(false, new List<BankingArtifact>(),
                "Artifact response was null; expected an array.");
        return new ArtifactRetrievalResult(true, artifacts);
    }

    protected override async Task<PostingExecutionResult> ExecutePostingCoreAsync(
        PostingExecutionRequest request, CancellationToken ct)
    {
        var payload = JsonSerializer.Serialize(new
        {
            accountId = request.AccountId,
            amount = request.Amount,
            currency = request.Currency,
            postingType = request.PostingType,
            valueDate = request.ValueDate.ToString("yyyy-MM-dd"),
            reference = request.Reference,
            counterpartyAccount = request.CounterpartyAccount,
            counterpartyName = request.CounterpartyName,
            remittanceInfo = request.RemittanceInfo,
            bookingInstructionId = request.BookingInstructionId,
            uetr = request.Uetr,
            authorizedBy = request.AuthorizedBy,
            paymentId = request.PaymentId,
            instructionHash = request.InstructionHash,
            executionId = request.ExecutionId
        });

        var content = new StringContent(payload, System.Text.Encoding.UTF8, "application/json");
        var response = await _httpClient.PostAsync($"{_gatewayUrl}/api/v1/postings/execute", content, ct);

        if (!response.IsSuccessStatusCode)
        {
            var errorBody = await response.Content.ReadAsStringAsync(ct);
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                $"{SystemName} returned HTTP {response.StatusCode}", errorBody);
        }

        var resultContent = await response.Content.ReadAsStringAsync(ct);
        var result = JsonSerializer.Deserialize<PostingExecutionResult>(resultContent,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new PostingExecutionResult(false, null, PostingStates.UNKNOWN, null, "Failed to parse response");
    }

    protected override async Task<NostroQueryResult> QueryNostroCoreAsync(
        NostroQueryRequest request, CancellationToken ct)
    {
        var asOf = request.AsOfDate?.ToString("yyyy-MM-dd") ?? DateTime.UtcNow.ToString("yyyy-MM-dd");
        var relativePathAndQuery = $"api/v1/nostro/{Uri.EscapeDataString(request.NostroAccountId)}?asOfDate={asOf}";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);

        if (!response.IsSuccessStatusCode)
            return new NostroQueryResult(false, request.NostroAccountId, 0, 0, null, null,
                request.Currency ?? "USD", DateTime.UtcNow, ErrorMessage: $"{SystemName} returned HTTP {response.StatusCode}");

        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        var result = JsonSerializer.Deserialize<NostroQueryResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new NostroQueryResult(false, request.NostroAccountId, 0, 0, null, null,
            request.Currency ?? "USD", DateTime.UtcNow, ErrorMessage: "Failed to parse response");
    }
}
