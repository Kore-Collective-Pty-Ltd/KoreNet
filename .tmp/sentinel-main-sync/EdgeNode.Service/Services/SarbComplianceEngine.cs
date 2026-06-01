using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface IComplianceEngine
{
    Task<ComplianceResult> ValidateTransactionAsync(TransactionRelayRequest transaction);
    Task<bool> SubmitRegulatoryReportAsync(string reportType, object reportData);
    ComplianceStatus GetCurrentStatus();
}

public sealed class SarbComplianceEngine : IComplianceEngine
{
    private readonly ComplianceConfiguration _config;
    private readonly BankConfiguration _bank;
    private readonly ILogger<SarbComplianceEngine> _logger;
    private long _totalValidations;
    private long _failedValidations;
    private DateTimeOffset _lastAuditAt = DateTimeOffset.UtcNow;

    public SarbComplianceEngine(
        IOptions<ComplianceConfiguration> config,
        IOptions<BankConfiguration> bank,
        ILogger<SarbComplianceEngine> logger)
    {
        _config = config.Value;
        _bank = bank.Value;
        _logger = logger;
    }

    public async Task<ComplianceResult> ValidateTransactionAsync(TransactionRelayRequest transaction)
    {
        Interlocked.Increment(ref _totalValidations);
        var flags = new List<string>();

        var sarbStatus = await ValidateSarbRulesAsync(transaction, flags);
        var popiaStatus = await ValidatePopiaRulesAsync(transaction, flags);
        var amlStatus = await ValidateAmlAsync(transaction, flags);

        var passed = sarbStatus == "PASS" && popiaStatus == "PASS" && amlStatus == "PASS";

        if (!passed)
        {
            Interlocked.Increment(ref _failedValidations);
            _logger.LogWarning(
                "Transaction {TransactionId} failed compliance: SARB={SarbStatus} POPIA={PopiaStatus} AML={AmlStatus}",
                transaction.TransactionId, sarbStatus, popiaStatus, amlStatus);
        }

        return new ComplianceResult
        {
            Passed = passed,
            SarbStatus = sarbStatus,
            PopiaStatus = popiaStatus,
            AmlStatus = amlStatus,
            Flags = flags,
            ValidatedAt = DateTimeOffset.UtcNow,
            ValidatorNodeId = $"edge-{_bank.Code.ToLowerInvariant()}"
        };
    }

    public async Task<bool> SubmitRegulatoryReportAsync(string reportType, object reportData)
    {
        if (!_config.RealTimeReporting)
            return true;

        _logger.LogInformation(
            "Submitting {ReportType} report to SARB for bank {BankCode}",
            reportType, _bank.Code);

        // In production, this submits to SARB reporting API
        await Task.CompletedTask;
        _lastAuditAt = DateTimeOffset.UtcNow;
        return true;
    }

    public ComplianceStatus GetCurrentStatus()
    {
        return new ComplianceStatus
        {
            SarbCompliant = _config.SarbEnabled,
            PopiaCompliant = _config.PopiaEnabled,
            LastAuditAt = _lastAuditAt,
            PendingReports = 0,
            NextReportDue = _lastAuditAt.AddDays(1)
        };
    }

    private Task<string> ValidateSarbRulesAsync(TransactionRelayRequest transaction, List<string> flags)
    {
        if (!_config.SarbEnabled)
            return Task.FromResult("SKIP");

        // SARB reporting threshold: ZAR 25,000 for cross-border
        if (transaction.Currency == "ZAR" && transaction.Amount > 25_000 &&
            transaction.DestinationBank != transaction.SourceBank)
        {
            flags.Add("SARB_CROSS_BORDER_THRESHOLD");
        }

        // SARB large transaction reporting: ZAR 50,000,000
        if (transaction.Currency == "ZAR" && transaction.Amount > 50_000_000)
        {
            flags.Add("SARB_LARGE_TRANSACTION");
        }

        // Validate UETR format for SWIFT compliance
        if (string.IsNullOrEmpty(transaction.Uetr) ||
            !Guid.TryParse(transaction.Uetr, out _))
        {
            flags.Add("INVALID_UETR_FORMAT");
            return Task.FromResult("FAIL");
        }

        return Task.FromResult("PASS");
    }

    private Task<string> ValidatePopiaRulesAsync(TransactionRelayRequest transaction, List<string> flags)
    {
        if (!_config.PopiaEnabled)
            return Task.FromResult("SKIP");

        // POPIA: ensure personal data does not cross borders without consent
        if (transaction.Metadata.ContainsKey("personal_data") &&
            _config.DataResidency == "ZA")
        {
            flags.Add("POPIA_DATA_RESIDENCY_CHECK");
        }

        return Task.FromResult("PASS");
    }

    private Task<string> ValidateAmlAsync(TransactionRelayRequest transaction, List<string> flags)
    {
        // AML: suspicious transaction patterns
        if (transaction.Amount > 100_000_000)
        {
            flags.Add("AML_HIGH_VALUE");
        }

        return Task.FromResult("PASS");
    }
}
