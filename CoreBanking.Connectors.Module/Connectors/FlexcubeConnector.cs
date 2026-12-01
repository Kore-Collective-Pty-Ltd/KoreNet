using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using Microsoft.Extensions.Logging;
using System.Globalization;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace CoreBanking.Connectors.Module.Connectors;

/// <summary>
/// Oracle FLEXCUBE Universal Banking / OBDX (Oracle Banking Digital Experience) connector.
/// Uses Oracle Banking REST API (OBAPI) for all banking operations.
/// Auth: OAuth2 client credentials → Bearer token injected per request.
/// Endpoints: /digx/v1/... (Oracle Banking REST Service layer)
/// </summary>
public class FlexcubeConnector : CoreBankingConnectorBase
{
    public override string ConnectorId => "FLEXCUBE";
    public override string SystemName => "Oracle FLEXCUBE Universal Banking";

    private readonly string _gatewayUrl;
    private readonly string _branchPrefix;

    public FlexcubeConnector(
        ILogger<FlexcubeConnector> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
        : base(logger, auditTrail, lickSigner, httpClient)
    {
        _gatewayUrl = config["CoreBanking:Flexcube:GatewayUrl"]
            ?? Environment.GetEnvironmentVariable("FLEXCUBE_GATEWAY_URL")
            ?? throw new InvalidOperationException("FLEXCUBE_GATEWAY_URL not configured");
        _branchPrefix = config["CoreBanking:Flexcube:BranchPrefix"] ?? "001";
    }

    protected override async Task<ConnectorHealthResult> CheckHealthCoreAsync(CancellationToken ct)
    {
        var relativePathAndQuery = $"health";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        return new ConnectorHealthResult(
            response.IsSuccessStatusCode,
            ConnectorId, SystemName, Version, DateTime.UtcNow,
            response.IsSuccessStatusCode ? null : $"HTTP {response.StatusCode}",
            new Dictionary<string, object>
            {
                ["endpoint"] = _gatewayUrl,
                ["statusCode"] = (int)response.StatusCode
            });
    }

    protected override async Task<AccountDiscoveryResult> DiscoverAccountsCoreAsync(
        AccountDiscoveryRequest request, CancellationToken ct)
    {
        var queryParams = $"?institutionId={Uri.EscapeDataString(request.InstitutionId)}";
        if (!string.IsNullOrEmpty(request.BranchCode)) queryParams += $"&branchCode={Uri.EscapeDataString(request.BranchCode)}";
        if (!string.IsNullOrEmpty(request.AccountType)) queryParams += $"&accountType={Uri.EscapeDataString(request.AccountType)}";
        if (!string.IsNullOrEmpty(request.Currency)) queryParams += $"&currency={Uri.EscapeDataString(request.Currency)}";
        queryParams += $"&maxResults={request.MaxResults}";

        var relativePathAndQuery = $"api/v1/accounts/discover{queryParams}";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        if (!response.IsSuccessStatusCode)
        {
            return new AccountDiscoveryResult(false, new List<DiscoveredAccount>(), 0,
                ErrorMessage: $"Flexcube returned HTTP {response.StatusCode}");
        }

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

        if (!response.IsSuccessStatusCode)
        {
            return new LedgerStateResult(false, request.AccountId, 0, 0, null, null,
                request.Currency ?? "USD", DateTime.UtcNow, DateTime.UtcNow,
                $"Flexcube returned HTTP {response.StatusCode}");
        }

        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        var result = JsonSerializer.Deserialize<LedgerStateResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new LedgerStateResult(false, request.AccountId, 0, 0, null, null,
            request.Currency ?? "USD", DateTime.UtcNow, DateTime.UtcNow, "Failed to parse response");
    }

    protected override async Task<TransactionRetrievalResult> RetrieveTransactionsCoreAsync(
        TransactionRetrievalRequest request, CancellationToken ct)
    {
        var queryParams = $"?fromDate={request.FromDate:yyyy-MM-dd}&toDate={request.ToDate:yyyy-MM-dd}";
        if (!string.IsNullOrEmpty(request.Currency)) queryParams += $"&currency={Uri.EscapeDataString(request.Currency)}";
        if (request.MinAmount.HasValue) queryParams += $"&minAmount={Uri.EscapeDataString(request.MinAmount.Value.ToString(CultureInfo.InvariantCulture))}";
        if (request.MaxAmount.HasValue) queryParams += $"&maxAmount={Uri.EscapeDataString(request.MaxAmount.Value.ToString(CultureInfo.InvariantCulture))}";
        if (!string.IsNullOrEmpty(request.Reference)) queryParams += $"&reference={Uri.EscapeDataString(request.Reference)}";
        queryParams += $"&maxResults={request.MaxResults}";
        if (!string.IsNullOrEmpty(request.ContinuationToken)) queryParams += $"&continuationToken={Uri.EscapeDataString(request.ContinuationToken)}";

        var relativePathAndQuery = $"api/v1/accounts/{Uri.EscapeDataString(request.AccountId)}/transactions{queryParams}";
        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);

        if (!response.IsSuccessStatusCode)
        {
            return new TransactionRetrievalResult(false, new List<CoreBankingTransaction>(), 0,
                ErrorMessage: $"Flexcube returned HTTP {response.StatusCode}");
        }

        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
        {
            if (content.Trim() == "null")
                return new TransactionRetrievalResult(false, new List<CoreBankingTransaction>(), 0,
                    ErrorMessage: "Transaction response was null; expected an array.");
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        }
        var txns = JsonSerializer.Deserialize<List<CoreBankingTransaction>>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        if (txns is null)
            return new TransactionRetrievalResult(false, new List<CoreBankingTransaction>(), 0,
                ErrorMessage: "Transaction response was null; expected an array.");
        return new TransactionRetrievalResult(true, txns, txns.Count);
    }

    protected override async Task<PostingStatusResult> QueryPostingStatusCoreAsync(
        PostingStatusRequest request, CancellationToken ct)
    {
        var relativePathAndQuery = $"api/v1/transactions/{Uri.EscapeDataString(request.TransactionId)}/status";
        if (!string.IsNullOrEmpty(request.Uetr)) relativePathAndQuery += $"?uetr={Uri.EscapeDataString(request.Uetr)}";

        using var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_gatewayUrl}/{relativePathAndQuery}");
        using var response = await _httpClient.SendAsync(httpRequest, ct);
        if (!response.IsSuccessStatusCode)
        {
            return new PostingStatusResult(false, request.TransactionId, PostingStates.UNKNOWN,
                null, null, null, null, null, $"Flexcube returned HTTP {response.StatusCode}");
        }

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
        {
            return new ArtifactRetrievalResult(false, new List<BankingArtifact>(),
                $"Flexcube returned HTTP {response.StatusCode}");
        }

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
                $"Flexcube returned HTTP {response.StatusCode}", errorBody);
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
        {
            return new NostroQueryResult(false, request.NostroAccountId, 0, 0, null, null,
                request.Currency ?? "USD", DateTime.UtcNow, ErrorMessage: $"Flexcube returned HTTP {response.StatusCode}");
        }

        var content = await response.Content.ReadAsStringAsync(ct);
        if (!CoreBanking.Connectors.Module.Services.CoreBankingReadPayloadValidator.IsValid(relativePathAndQuery, content))
            throw new System.IO.InvalidDataException("Invalid core-banking read evidence.");
        var result = JsonSerializer.Deserialize<NostroQueryResult>(content,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return result ?? new NostroQueryResult(false, request.NostroAccountId, 0, 0, null, null,
            request.Currency ?? "USD", DateTime.UtcNow, ErrorMessage: "Failed to parse response");
    }
}
