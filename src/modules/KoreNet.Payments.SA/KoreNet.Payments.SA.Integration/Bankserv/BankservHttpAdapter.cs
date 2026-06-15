using System.Net.Http.Json;
using System.Text.Json;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Integration.Bankserv;

public sealed class BankservHttpAdapter : IBankservAdapter
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<BankservHttpAdapter> _logger;
    private readonly BankservOptions _options;

    public BankservHttpAdapter(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<BankservHttpAdapter> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
        _options = new BankservOptions();
        configuration.GetSection("Bankserv").Bind(_options);

        _httpClient.BaseAddress = new Uri(_options.BaseUrl);
        _httpClient.Timeout = TimeSpan.FromSeconds(_options.TimeoutSeconds);
        _httpClient.DefaultRequestHeaders.Add("X-Bankserv-Client-Id", _options.ClientId);
    }

    public async Task<BankservSubmissionResult> SubmitForClearingAsync(
        Transaction transaction,
        CancellationToken ct = default)
    {
        var request = new BankservSubmissionRequest
        {
            TransactionReference = transaction.KoreId,
            Uetr = transaction.Uetr ?? Guid.NewGuid().ToString("D"),
            DebtorAccount = transaction.DebtorAccountNumber ?? string.Empty,
            DebtorBranchCode = transaction.DebtorBranchCode ?? string.Empty,
            DebtorName = transaction.DebtorAccountHolder ?? string.Empty,
            CreditorAccount = transaction.CreditorAccountNumber ?? string.Empty,
            CreditorBranchCode = transaction.CreditorBranchCode ?? string.Empty,
            CreditorName = transaction.CreditorAccountHolder ?? string.Empty,
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            ValueDate = transaction.ValueDate ?? DateTime.UtcNow.Date,
            RemittanceInformation = transaction.RemittanceInformation ?? string.Empty,
            TransactionType = MapTransactionType(transaction.TransactionType),
            InstructionId = transaction.InstructionId ?? transaction.KoreId
        };

        _logger.LogInformation(
            "Submitting transaction to Bankserv: {KoreId} Amount={Amount} {Currency}",
            transaction.KoreId, transaction.Amount, transaction.Currency);

        var response = await _httpClient.PostAsJsonAsync(
            "/api/v1/transactions/submit", request, ct);

        var responseBody = await response.Content.ReadAsStringAsync(ct);

        if (response.IsSuccessStatusCode)
        {
            var result = JsonSerializer.Deserialize<BankservApiResponse>(responseBody,
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

            _logger.LogInformation(
                "Bankserv submission successful: {KoreId} BankservRef={BankservRef}",
                transaction.KoreId, result?.BankservReference);

            return new BankservSubmissionResult
            {
                IsSuccess = true,
                BankservReference = result?.BankservReference ?? string.Empty,
                ActionCode = result?.ActionCode ?? "0000",
                TransactionCode = result?.TransactionCode,
                SubmittedAt = DateTime.UtcNow,
                RawResponse = responseBody
            };
        }

        _logger.LogError(
            "Bankserv submission failed: {KoreId} Status={Status} Response={Response}",
            transaction.KoreId, response.StatusCode, responseBody);

        return new BankservSubmissionResult
        {
            IsSuccess = false,
            BankservReference = string.Empty,
            ActionCode = string.Empty,
            ErrorCode = ((int)response.StatusCode).ToString(),
            ErrorMessage = responseBody,
            SubmittedAt = DateTime.UtcNow,
            RawResponse = responseBody
        };
    }

    public async Task<BankservReconciliationResult> ReconcileAsync(
        DateTime settlementDate,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Fetching Bankserv reconciliation for {Date:yyyy-MM-dd}", settlementDate);

        var response = await _httpClient.GetAsync(
            $"/api/v1/reconciliation/{settlementDate:yyyy-MM-dd}", ct);

        var responseBody = await response.Content.ReadAsStringAsync(ct);

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError(
                "Bankserv reconciliation fetch failed: Status={Status} Response={Response}",
                response.StatusCode, responseBody);

            return new BankservReconciliationResult
            {
                SettlementDate = settlementDate,
                TotalTransactions = 0,
                MatchedTransactions = 0,
                UnmatchedTransactions = 0,
                TotalSettledAmount = 0m,
                Currency = "ZAR",
                Items = Array.Empty<BankservReconciliationItem>()
            };
        }

        var result = JsonSerializer.Deserialize<BankservReconciliationApiResponse>(responseBody,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

        var items = (result?.Transactions ?? Array.Empty<BankservReconciliationApiItem>())
            .Select(t => new BankservReconciliationItem
            {
                BankservReference = t.BankservReference,
                Status = t.Status,
                Amount = t.Amount,
                ErrorCode = t.ErrorCode
            })
            .ToArray();

        var matched = items.Count(i => i.Status == "SETTLED");
        var totalSettled = items.Where(i => i.Status == "SETTLED").Sum(i => i.Amount);

        _logger.LogInformation(
            "Bankserv reconciliation fetched: {Count} transactions for {Date:yyyy-MM-dd}",
            items.Length, settlementDate);

        return new BankservReconciliationResult
        {
            SettlementDate = settlementDate,
            TotalTransactions = items.Length,
            MatchedTransactions = matched,
            UnmatchedTransactions = items.Length - matched,
            TotalSettledAmount = totalSettled,
            Currency = "ZAR",
            Items = items
        };
    }

    public async Task<BankservStatusResult> QueryStatusAsync(
        string bankservReference,
        CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync(
            $"/api/v1/transactions/{bankservReference}/status", ct);

        var responseBody = await response.Content.ReadAsStringAsync(ct);

        if (!response.IsSuccessStatusCode)
        {
            return new BankservStatusResult
            {
                BankservReference = bankservReference,
                Status = "UNKNOWN",
                ResponseMessage = responseBody
            };
        }

        var result = JsonSerializer.Deserialize<BankservStatusApiResponse>(responseBody,
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

        return new BankservStatusResult
        {
            BankservReference = bankservReference,
            Status = result?.Status ?? "UNKNOWN",
            ClearingRail = ClearingRail.Bankserv,
            SettlementTimestamp = result?.SettlementTimestamp,
            ResponseCode = result?.ResponseCode,
            ResponseMessage = result?.ResponseMessage
        };
    }

    private static string MapTransactionType(TransactionType type) => type switch
    {
        TransactionType.Credit => "CR",
        TransactionType.Debit => "DR",
        TransactionType.Transfer => "TF",
        TransactionType.Settlement => "ST",
        TransactionType.Reversal => "RV",
        TransactionType.Adjustment => "AJ",
        _ => "OT"
    };
}

public sealed class BankservOptions
{
    public string BaseUrl { get; set; } = "https://api.bankserv.co.za";
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public int TimeoutSeconds { get; set; } = 30;
}

internal sealed class BankservSubmissionRequest
{
    public string TransactionReference { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string DebtorAccount { get; set; } = string.Empty;
    public string DebtorBranchCode { get; set; } = string.Empty;
    public string DebtorName { get; set; } = string.Empty;
    public string CreditorAccount { get; set; } = string.Empty;
    public string CreditorBranchCode { get; set; } = string.Empty;
    public string CreditorName { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ValueDate { get; set; }
    public string RemittanceInformation { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
    public string InstructionId { get; set; } = string.Empty;
}

internal sealed class BankservApiResponse
{
    public string BankservReference { get; set; } = string.Empty;
    public string TransactionCode { get; set; } = string.Empty;
    public string ActionCode { get; set; } = string.Empty;
}

internal sealed class BankservReconciliationApiResponse
{
    public BankservReconciliationApiItem[] Transactions { get; set; } = Array.Empty<BankservReconciliationApiItem>();
}

internal sealed class BankservReconciliationApiItem
{
    public string BankservReference { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string? ErrorCode { get; set; }
}

internal sealed class BankservStatusApiResponse
{
    public string Status { get; set; } = string.Empty;
    public string? ResponseCode { get; set; }
    public string? ResponseMessage { get; set; }
    public DateTime? SettlementTimestamp { get; set; }
}
