using System.Globalization;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.SettlementTruth;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the emergency-payroll rail path.
/// Process-wide in-memory implementations of the Common.Fabric/SettlementTruth
/// contracts; production deployments must back them with a durable store — the
/// fail-closed semantics are identical.
/// </summary>
internal static class PnrSettlementTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();
    public static readonly InMemoryInternalOutcomeDecisionLedger DecisionLedger = new();
}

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

        // GUARD — payment-identity dedupe: the same paymentId + instructionHash can
        // never execute twice across retries, concurrent agents, delayed callbacks or
        // failover. The hash binds rail, amount, currency and the full beneficiary
        // destination, so a mutated destination is a different instruction, not a retry.
        var paymentId = PayrollPaymentId(release, line);
        var instructionHash = HashRailInstruction("EFT", release, line);
        var executionId = $"exec-{paymentId}-{Guid.NewGuid():N}";
        var gate = await PnrSettlementTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(paymentId, instructionHash), executionId, "PNR-PAYROLL-RAIL", ct);
        if (!gate.Granted)
        {
            return new RailLineResult(false, null, null,
                $"TRUTH_GUARD_{gate.Code}: {gate.Detail}");
        }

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
            {
                await PnrSettlementTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
                return new RailLineResult(false, null, null, body);
            }

            using var doc = JsonDocument.Parse(body);
            var refFromApi = doc.RootElement.TryGetProperty("eftReference", out var r) ? r.GetString()
                : doc.RootElement.TryGetProperty("transactionId", out var t) ? t.GetString()
                : eftRef;
            var eftReference = refFromApi ?? eftRef;

            // GUARD — evidence-class recording: rail acceptance is a TRANSPORT ACK.
            // It is never beneficiary credit; no authenticated beneficiary-credit
            // evidence channel exists on this path, so the credit leg stays open.
            var ack = await RecordTransportAckAsync(release, line, paymentId, instructionHash, null, ct);
            if (!ack.Accepted)
                _logger.LogWarning("EFT transport-ack evidence rejected for {PaymentId}: {Code} {Detail}", paymentId, ack.Code, ack.Detail);
            await PnrSettlementTruthGuards.DuplicateExecutions.MarkCompletedAsync(executionId, eftReference, ct);
            return new RailLineResult(true, eftReference, null, null);
        }
        catch (Exception ex)
        {
            // Ambiguous submission outcome — block automatic resubmission until resolved with evidence.
            await PnrSettlementTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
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

        var koreId = PayrollPaymentId(release, line);

        // GUARD — payment-identity dedupe (see ExecuteEftAsync): same paymentId +
        // instructionHash may never execute twice; indeterminate blocks resubmission.
        var instructionHash = HashRailInstruction("PACS008", release, line);
        var executionId = $"exec-{koreId}-{Guid.NewGuid():N}";
        var gate = await PnrSettlementTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(koreId, instructionHash), executionId, "PNR-PAYROLL-RAIL", ct);
        if (!gate.Granted)
        {
            return new RailLineResult(false, null, null,
                $"TRUTH_GUARD_{gate.Code}: {gate.Detail}");
        }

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
            {
                await PnrSettlementTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, ct);
                return new RailLineResult(false, null, null, body);
            }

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

            // GUARD — evidence-class recording: pacs.008 generation/acceptance is a
            // TRANSPORT ACK at most. Rail settlement and beneficiary credit are
            // separate facts this path cannot supply — they stay outstanding.
            var ack = await RecordTransportAckAsync(release, line, koreId, instructionHash, uetrOut, ct);
            if (!ack.Accepted)
                _logger.LogWarning("pacs.008 transport-ack evidence rejected for {PaymentId}: {Code} {Detail}", koreId, ack.Code, ack.Detail);
            await PnrSettlementTruthGuards.DuplicateExecutions.MarkCompletedAsync(executionId, messageId, ct);
            return new RailLineResult(true, messageId, uetrOut, null);
        }
        catch (Exception ex)
        {
            await PnrSettlementTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, ct);
            return new RailLineResult(false, null, null, ex.Message);
        }
    }

    private static string PayrollPaymentId(EmergencyPayrollRelease release, EmergencyPayrollPaymentLine line)
        => $"EPR-{release.TicketId}-{line.BeneficiaryId}";

    private static string HashRailInstruction(string rail, EmergencyPayrollRelease release, EmergencyPayrollPaymentLine line)
    {
        var canonical = string.Join("|",
            rail,
            release.TicketId,
            line.BeneficiaryId,
            line.Amount.ToString(CultureInfo.InvariantCulture),
            line.Currency,
            line.DestinationAccountNumber ?? string.Empty,
            line.DestinationAccountHolder ?? string.Empty,
            line.BeneficiaryBic ?? string.Empty,
            line.DestinationBranchCode ?? string.Empty,
            line.DestinationBankName ?? string.Empty,
            line.SsiRef ?? string.Empty);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
    }

    private static Task<EvidenceAcceptanceResult> RecordTransportAckAsync(
        EmergencyPayrollRelease release,
        EmergencyPayrollPaymentLine line,
        string paymentId,
        string instructionHash,
        string? uetr,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-EPR-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.TransportAck,
            PaymentId: paymentId,
            Amount: line.Amount,
            Currency: line.Currency,
            Issuer: "korenet-pnr-payroll-rail",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: instructionHash,
            CorrelationId: release.CorrelationId.ToString());
        return PnrSettlementTruthGuards.EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentId, line.Amount, line.Currency, uetr), ct);
    }
}
