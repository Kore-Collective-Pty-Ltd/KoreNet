using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Messaging.ServiceBus;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class BroadcastService : IBroadcastService
{
    private readonly ILogger<BroadcastService> _logger;
    private readonly BroadcastConfig _config;
    private readonly ServiceBusClient? _serviceBusClient;

    public BroadcastService(
        ILogger<BroadcastService> logger,
        IOptions<BroadcastConfig> config,
        IConfiguration configuration)
    {
        _logger = logger;
        _config = config.Value;

        var connectionString = configuration["ServiceBus:ConnectionString"];
        if (!string.IsNullOrEmpty(connectionString))
        {
            _serviceBusClient = new ServiceBusClient(connectionString);
        }
    }

    public async Task<BroadcastReport> BroadcastAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Starting broadcast for bank case {BankCaseId}", bankCase.Id);

        var report = new BroadcastReport
        {
            BankCaseId = bankCase.Id,
            BroadcastedAt = DateTime.UtcNow
        };

        var payload = CreateBroadcastPayload(bankCase);

        if (_config.BroadcastTargets.ULL)
        {
            var result = await BroadcastToTargetAsync("ULL", payload, cancellationToken);
            report.Targets.Add(result);
        }

        if (_config.BroadcastTargets.UBL)
        {
            var result = await BroadcastToTargetAsync("UBL", payload, cancellationToken);
            report.Targets.Add(result);
        }

        if (_config.BroadcastTargets.UAL)
        {
            var result = await BroadcastToTargetAsync("UAL", payload, cancellationToken);
            report.Targets.Add(result);
        }

        if (_config.BroadcastTargets.KoreLedger)
        {
            var result = await BroadcastToTargetAsync("KoreLedger", payload, cancellationToken);
            report.Targets.Add(result);
        }

        if (_config.BroadcastTargets.CoreLedger)
        {
            var result = await BroadcastToTargetAsync("CoreLedger", payload, cancellationToken);
            report.Targets.Add(result);
        }

        report.AllTargetsSuccessful = report.Targets.All(t => t.Success);

        var reportJson = JsonSerializer.Serialize(report);
        using var sha256 = SHA256.Create();
        report.ReportHash = Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(reportJson))).ToLowerInvariant();

        _logger.LogInformation("Broadcast complete for bank case {BankCaseId}. Success: {Success}, Targets: {Count}", 
            bankCase.Id, report.AllTargetsSuccessful, report.Targets.Count);

        return report;
    }

    public async Task<BroadcastTargetResult> BroadcastToULLAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var payload = CreateBroadcastPayload(bankCase);
        return await BroadcastToTargetAsync("ULL", payload, cancellationToken);
    }

    public async Task<BroadcastTargetResult> BroadcastToUBLAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var payload = CreateBroadcastPayload(bankCase);
        return await BroadcastToTargetAsync("UBL", payload, cancellationToken);
    }

    public async Task<BroadcastTargetResult> BroadcastToUALAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var payload = CreateBroadcastPayload(bankCase);
        return await BroadcastToTargetAsync("UAL", payload, cancellationToken);
    }

    private async Task<BroadcastTargetResult> BroadcastToTargetAsync(string targetName, BroadcastPayload payload, CancellationToken cancellationToken)
    {
        var result = new BroadcastTargetResult
        {
            TargetName = targetName,
            BroadcastedAt = DateTime.UtcNow
        };

        try
        {
            if (_serviceBusClient != null)
            {
                var topicName = $"korenet.{targetName.ToLowerInvariant()}.broadcast";
                var sender = _serviceBusClient.CreateSender(topicName);

                // PRODUCTION: Message ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: BroadcastToTargetAsync requires real KoreID service for message ID generation");
                throw new InvalidOperationException("Service Bus message ID generation requires real KoreID service integration. No Guid.NewGuid() message IDs allowed in production.");

                message.ApplicationProperties["TargetLedger"] = targetName;
                message.ApplicationProperties["BroadcastTimestamp"] = DateTime.UtcNow.ToString("O");

                await sender.SendMessageAsync(message, cancellationToken);
                
                result.Success = true;
                result.MessageId = message.MessageId;
            }
            else
            {
                // PRODUCTION: ServiceBus must be configured - no simulated broadcasts allowed
                _logger.LogError("PRODUCTION: ServiceBus not configured - no simulated broadcasts allowed in production");
                throw new InvalidOperationException("ServiceBus must be configured for production broadcasts. No simulated broadcasts with Guid.NewGuid() message IDs allowed.");
            }

            _logger.LogInformation("Broadcast to {Target} successful, message ID: {MessageId}", 
                targetName, result.MessageId);
        }
        catch (Exception ex)
        {
            result.Success = false;
            result.ErrorMessage = ex.Message;
            _logger.LogError(ex, "Broadcast to {Target} failed", targetName);
        }

        return result;
    }

    private BroadcastPayload CreateBroadcastPayload(BankCase bankCase)
    {
        var payload = new BroadcastPayload
        {
            BankCaseId = bankCase.Id,
            BankName = bankCase.BankName,
            BIC = bankCase.BIC,
            State = bankCase.State.ToString(),
            BroadcastTimestamp = DateTime.UtcNow
        };

        foreach (var account in bankCase.VerifiedAccounts.Where(a => a.State == AccountState.ACTIVE_CUSTOMER_FACING))
        {
            payload.Accounts.Add(new BroadcastAccountRecord
            {
                AccountId = account.Id,
                AccountNumber = account.AccountNumber,
                IBAN = account.IBAN,
                Currency = account.Currency,
                Type = account.Type.ToString(),
                State = account.State.ToString()
            });
        }

        if (bankCase.ReconciliationReport != null)
        {
            payload.ReconciliationHash = bankCase.ReconciliationReport.ReportHash;
            payload.IsReconciled = bankCase.ReconciliationReport.IsReconciled;
        }

        foreach (var evidenceHash in bankCase.ReconciliationReport?.EvidenceHashes ?? new List<EvidenceHashRecord>())
        {
            payload.EvidenceHashes.Add(evidenceHash.Hash);
        }

        return payload;
    }
}
