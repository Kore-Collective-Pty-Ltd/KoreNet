using System.Net.Http.Json;
using System.Text.Json;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrEmergencyPayrollPaymentRailExecutor
{
    Task<RailExecutionResult> SendMt199Async(EmergencyPayrollRelease release, string mt199Text, string mt199Ref, CancellationToken ct);
    Task<RailLineResult> ExecuteEftAsync(EmergencyPayrollRelease release, EmergencyPayrollPaymentLine line, string eftBatchRef, CancellationToken ct);
    Task<RailLineResult> ExecutePacs008Async(EmergencyPayrollRelease release, EmergencyPayrollPaymentLine line, CancellationToken ct);
}

public sealed record RailExecutionResult(bool Success, string? ExternalRef, string? Error);
public sealed record RailLineResult(bool Success, string? Reference, string? Uetr, string? Error);

public sealed class PnrEmergencyPayrollPaymentRailExecutor : IPnrEmergencyPayrollPaymentRailExecutor
{
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrEmergencyPayrollPaymentRailExecutor> _logger;

    public PnrEmergencyPayrollPaymentRailExecutor(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<PnrEmergencyPayrollPaymentRailExecutor> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _logger = logger;
    }

    private string BaseUrl =>
        (_configuration["PnrEmergencyPayroll:KoreNetApiBaseUrl"]
         ?? Environment.GetEnvironmentVariable("KORENET_API_URL")
         ?? "http://localhost:5000").TrimEnd('/');

    private bool DryRun => _configuration.GetValue("PnrEmergencyPayroll:DryRun", false);

    private string Endpoint(string configKey, string defaultPath)
    {
        var configured = _configuration[$"PnrEmergencyPayroll:{configKey}"];
        var path = string.IsNullOrWhiteSpace(configured) ? defaultPath : configured.Trim();
        if (Uri.TryCreate(path, UriKind.Absolute, out _))
            return path;
        return $"{BaseUrl}/{path.TrimStart('/')}";
    }

    private void ApplyAuth(HttpRequestMessage request)
    {
        var token = _configuration["PnrEmergencyPayroll:ApiBearer"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_BEARER");
        if (!string.IsNullOrWhiteSpace(token))
            request.Headers.TryAddWithoutValidation("Authorization", $"Bearer {token}");
        var apiKey = Environment.GetEnvironmentVariable("CRM_API_KEY");
        if (!string.IsNullOrWhiteSpace(apiKey))
            request.Headers.TryAddWithoutValidation("X-API-Key", apiKey);
    }

    public async Task<RailExecutionResult> SendMt199Async(
        EmergencyPayrollRelease release,
        string mt199Text,
        string mt199Ref,
        CancellationToken ct)
    {
        if (DryRun)
            return new RailExecutionResult(true, mt199Ref, "DRY_RUN");

        var senderBic = _configuration["PnrEmergencyPayroll:SenderBic"] ?? "SBZAZAJJ";
        var receiverBic = _configuration["PnrEmergencyPayroll:ReceiverBic"] ?? "SBZAZAJJ";
        var payload = new
        {
            messageId = mt199Ref,
            relatedReference = release.TicketId,
            narrative = mt199Text.Split('\n', StringSplitOptions.RemoveEmptyEntries).ToList(),
            senderBic,
            receiverBic
        };

        using var request = new HttpRequestMessage(HttpMethod.Post, Endpoint("Mt199Path", "/api/v1/swift-pacs/mt199/generate"))
        {
            Content = JsonContent.Create(payload)
        };
        ApplyAuth(request);

        try
        {
            var response = await _httpClient.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("MT199 rail failed {Status}: {Body}", response.StatusCode, body);
                return new RailExecutionResult(false, null, body);
            }
            return new RailExecutionResult(true, mt199Ref, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MT199 rail exception");
            return new RailExecutionResult(false, null, ex.Message);
        }
    }

    public async Task<RailLineResult> ExecuteEftAsync(
        EmergencyPayrollRelease release,
        EmergencyPayrollPaymentLine line,
        string eftBatchRef,
        CancellationToken ct)
    {
        var eftRef = $"{eftBatchRef}-{line.BeneficiaryId}";
        if (DryRun)
            return new RailLineResult(true, eftRef, null, "DRY_RUN");

        if (string.IsNullOrWhiteSpace(line.DestinationAccountNumber))
            return new RailLineResult(false, null, null, "Destination account required for EFT");

        var payload = new
        {
            amount = line.Amount,
            currency = line.Currency,
            transferType = "DOMESTIC_EFT",
            settlementCycle = "T+0",
            settlementMethod = "Standard Bank EFT",
            sourceAccountNumber = release.SourceSsiRef,
            sourceAccountHolder = release.SourceAccountLabel,
            sourceBankName = "Standard Bank",
            sourceSwiftCode = _configuration["PnrEmergencyPayroll:SenderBic"] ?? "SBZAZAJJ",
            destinationAccountNumber = line.DestinationAccountNumber,
            destinationAccountHolder = line.DestinationAccountHolder ?? line.BeneficiaryId,
            destinationBankName = line.DestinationBankName ?? "Beneficiary Bank",
            destinationSwiftCode = line.BeneficiaryBic,
            destinationBranchCode = line.DestinationBranchCode,
            ownReference = release.TicketId,
            recipientReference = $"PAYROLL-{line.BeneficiaryId}",
            orchestratorWorkflowId = release.CorrelationId.ToString()
        };

        using var request = new HttpRequestMessage(HttpMethod.Post, Endpoint("EftPath", "/api/Transfer/domestic-eft"))
        {
            Content = JsonContent.Create(payload)
        };
        ApplyAuth(request);

        try
        {
            var response = await _httpClient.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            if (!response.IsSuccessStatusCode)
                return new RailLineResult(false, null, null, body);

            using var doc = JsonDocument.Parse(body);
            var refFromApi = doc.RootElement.TryGetProperty("eftReference", out var r) ? r.GetString()
                : doc.RootElement.TryGetProperty("transactionId", out var t) ? t.GetString()
                : eftRef;
            return new RailLineResult(true, refFromApi ?? eftRef, null, null);
        }
        catch (Exception ex)
        {
            return new RailLineResult(false, null, null, ex.Message);
        }
    }

    public async Task<RailLineResult> ExecutePacs008Async(
        EmergencyPayrollRelease release,
        EmergencyPayrollPaymentLine line,
        CancellationToken ct)
    {
        var uetr = Guid.NewGuid().ToString();
        if (DryRun)
            return new RailLineResult(true, $"PACS008-EPR-{line.BeneficiaryId}", uetr, "DRY_RUN");

        if (string.IsNullOrWhiteSpace(line.BeneficiaryBic))
            return new RailLineResult(false, null, null, "Beneficiary BIC required for pacs.008");

        var koreId = $"EPR-{release.TicketId}-{line.BeneficiaryId}";
        var payload = new
        {
            koreId,
            uetr,
            amount = line.Amount,
            currency = line.Currency,
            senderBic = _configuration["PnrEmergencyPayroll:SenderBic"] ?? "SBZAZAJJ",
            senderName = release.SourceAccountLabel,
            senderAccount = release.SourceSsiRef,
            beneficiaryBic = line.BeneficiaryBic,
            beneficiaryName = line.DestinationAccountHolder ?? line.BeneficiaryId,
            beneficiaryAccount = line.DestinationAccountNumber ?? line.SsiRef
        };

        using var request = new HttpRequestMessage(HttpMethod.Post, Endpoint("Pacs008Path", "/api/v1/swift-pacs/pacs008/generate"))
        {
            Content = JsonContent.Create(payload)
        };
        ApplyAuth(request);

        try
        {
            var response = await _httpClient.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            if (!response.IsSuccessStatusCode)
                return new RailLineResult(false, null, null, body);

            using var doc = JsonDocument.Parse(body);
            var messageId = koreId;
            var uetrOut = uetr;
            if (doc.RootElement.TryGetProperty("data", out var data))
            {
                if (data.TryGetProperty("messageId", out var mid) && mid.GetString() is { } m)
                    messageId = m;
                if (data.TryGetProperty("uetr", out var u) && u.GetString() is { } uStr)
                    uetrOut = uStr;
            }
            return new RailLineResult(true, messageId, uetrOut, null);
        }
        catch (Exception ex)
        {
            return new RailLineResult(false, null, null, ex.Message);
        }
    }
}
