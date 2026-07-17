using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Options;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// CRM case creation escalation channel implementation.
/// Creates/updates cases in KoreNet CRM module or a simple Cases table.
/// </summary>
public class CrmEscalationService : ICrmEscalationService
{
    private readonly CrmEscalationOptions _options;
    private readonly ILogger<CrmEscalationService> _logger;
    private readonly HttpClient _httpClient;

    public string ChannelName => "CRM";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.CrmApiEndpoint);

    public CrmEscalationService(
        IOptions<CrmEscalationOptions> options,
        ILogger<CrmEscalationService> logger,
        HttpClient httpClient)
    {
        _options = options.Value;
        _logger = logger;
        _httpClient = httpClient;
    }

    public async Task<ChannelResult> SendEscalationAsync(EscalationPayload payload)
    {
        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        var result = new ChannelResult { Channel = ChannelName };

        try
        {
            if (!IsConfigured)
            {
                _logger.LogWarning("CRM escalation not configured, skipping");
                result.Success = false;
                result.Error = "CRM not configured";
                return result;
            }

            var casePayload = BuildCasePayload(payload);
            var caseId = await CreateOrUpdateCaseAsync(casePayload);

            result.Success = !string.IsNullOrEmpty(caseId);
            result.ReferenceId = caseId;

            _logger.LogInformation("CRM case created/updated for KoreId {KoreId}, level {Level}, caseId: {CaseId}",
                payload.KoreId, payload.EscalationLevel, caseId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating CRM case for KoreId {KoreId}", payload.KoreId);
            result.Success = false;
            result.Error = ex.Message;
        }
        finally
        {
            stopwatch.Stop();
            result.DurationMs = (int)stopwatch.ElapsedMilliseconds;
        }

        return result;
    }

    private CrmCasePayload BuildCasePayload(EscalationPayload payload)
    {
        var priority = payload.EscalationLevel switch
        {
            1 => "Low",
            2 => "Medium",
            3 => "High",
            4 => "Critical",
            _ => "Medium"
        };

        return new CrmCasePayload
        {
            KoreId = payload.KoreId,
            CaseType = "VisibilityEscalation",
            Title = $"Visibility Escalation L{payload.EscalationLevel}: {payload.Currency} {payload.Amount:N2} to {payload.BeneficiaryName ?? "Unknown"}",
            Description = BuildCaseDescription(payload),
            Priority = priority,
            Status = "Open",
            Category = "PaymentVisibility",
            SubCategory = "BeneficiaryNotConfirmed",
            EscalationLevel = payload.EscalationLevel,
            AssignedQueue = GetAssignedQueue(payload.EscalationLevel),
            RelatedTransferId = payload.TransferId,
            BeneficiaryName = payload.BeneficiaryName,
            BeneficiaryAccount = payload.BeneficiaryAccount,
            Bank = payload.Bank,
            Rail = payload.Rail,
            Amount = payload.Amount,
            Currency = payload.Currency,
            ValueDate = payload.ValueDate,
            Uetr = payload.Uetr,
            EftConfirmationId = payload.EftConfirmationId,
            CreditConfirmedAt = payload.FirstCreditConfirmedAt,
            TimeSinceCreditConfirmed = payload.TimeSinceCreditConfirmed,
            EscalationId = payload.EscalationId,
            CreatedAt = payload.EscalationTimestamp
        };
    }

    private string BuildCaseDescription(EscalationPayload payload)
    {
        return $@"
VISIBILITY ESCALATION - LEVEL {payload.EscalationLevel}

Payment Details:
- KoreId: {payload.KoreId}
- Amount: {payload.Currency} {payload.Amount:N2}
- Beneficiary: {payload.BeneficiaryName ?? "N/A"}
- Account: {payload.BeneficiaryAccount ?? "N/A"}
- Bank: {payload.Bank}
- Rail: {payload.Rail}
- Value Date: {payload.ValueDate:yyyy-MM-dd}

References:
- UETR: {payload.Uetr ?? "N/A"}
- EFT Confirmation: {payload.EftConfirmationId ?? "N/A"}
- Credit Confirmation: {payload.CreditConfirmationId ?? "N/A"}

Timeline:
- Credit Confirmed At: {payload.FirstCreditConfirmedAt:yyyy-MM-dd HH:mm:ss} UTC
- Time Since Credit: {FormatTimeSpan(payload.TimeSinceCreditConfirmed)}
- Escalation Timestamp: {payload.EscalationTimestamp:yyyy-MM-dd HH:mm:ss} UTC

Issue:
Beneficiary has not confirmed visibility of funds despite credit being confirmed.
Please investigate and contact beneficiary to confirm receipt.

Actions Required:
1. Contact beneficiary to confirm fund visibility
2. Check with receiving bank if needed
3. Update case with confirmation or escalate further
";
    }

    private string GetAssignedQueue(int escalationLevel)
    {
        return escalationLevel switch
        {
            1 => _options.Level1Queue ?? "OpsPayments",
            2 => _options.Level2Queue ?? "OpsEscalations",
            3 => _options.Level3Queue ?? "OpsManagement",
            4 => _options.Level4Queue ?? "OpsCritical",
            _ => "OpsPayments"
        };
    }

    private async Task<string?> CreateOrUpdateCaseAsync(CrmCasePayload casePayload)
    {
        try
        {
            var request = new HttpRequestMessage(HttpMethod.Post, $"{_options.CrmApiEndpoint}/cases/visibility");
            
            if (!string.IsNullOrEmpty(_options.CrmApiKey))
            {
                request.Headers.Add("X-API-Key", _options.CrmApiKey);
            }

            request.Content = JsonContent.Create(casePayload);

            var response = await _httpClient.SendAsync(request);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<CrmCaseResponse>();
                return result?.CaseId;
            }

            var error = await response.Content.ReadAsStringAsync();
            _logger.LogWarning("CRM API returned {StatusCode}: {Error}", response.StatusCode, error);
            return null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create CRM case");
            return null;
        }
    }

    private static string FormatTimeSpan(TimeSpan ts)
    {
        if (ts.TotalDays >= 1)
            return $"{(int)ts.TotalDays}d {ts.Hours}h {ts.Minutes}m";
        if (ts.TotalHours >= 1)
            return $"{(int)ts.TotalHours}h {ts.Minutes}m";
        return $"{(int)ts.TotalMinutes}m";
    }
}

/// <summary>
/// CRM case payload for API.
/// </summary>
public class CrmCasePayload
{
    public Guid KoreId { get; set; }
    public string CaseType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Priority { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string SubCategory { get; set; } = string.Empty;
    public int EscalationLevel { get; set; }
    public string AssignedQueue { get; set; } = string.Empty;
    public string? RelatedTransferId { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateOnly ValueDate { get; set; }
    public string? Uetr { get; set; }
    public string? EftConfirmationId { get; set; }
    public DateTime CreditConfirmedAt { get; set; }
    public TimeSpan TimeSinceCreditConfirmed { get; set; }
    public string EscalationId { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
}

/// <summary>
/// CRM case response from API.
/// </summary>
public class CrmCaseResponse
{
    public string? CaseId { get; set; }
    public string? Status { get; set; }
}

/// <summary>
/// Configuration options for CRM escalation.
/// </summary>
public class CrmEscalationOptions
{
    public string? CrmApiEndpoint { get; set; }
    public string? CrmApiKey { get; set; }
    public string? Level1Queue { get; set; }
    public string? Level2Queue { get; set; }
    public string? Level3Queue { get; set; }
    public string? Level4Queue { get; set; }
}
