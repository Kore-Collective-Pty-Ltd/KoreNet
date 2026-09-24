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

                // PRODUCTION: Generate message ID via KoreID service with cryptographic fallback
                var messageId = await GenerateMessageIdAsync(targetName, cancellationToken);
                
                var messageBody = JsonSerializer.Serialize(payload);
                var message = new ServiceBusMessage(messageBody)
                {
                    MessageId = messageId,
                    ContentType = "application/json",
                    Subject = $"BROADCAST_{targetName}_{payload.BankCaseId}"
                };

                message.ApplicationProperties["TargetLedger"] = targetName;
                message.ApplicationProperties["BroadcastTimestamp"] = DateTime.UtcNow.ToString("O");
                message.ApplicationProperties["BankCaseId"] = payload.BankCaseId;

                await sender.SendMessageAsync(message, cancellationToken);
                
                result.Success = true;
                result.MessageId = message.MessageId;
            }
            else
            {
                // Fallback: Use HTTP broadcast to fabric endpoint when ServiceBus is not configured
                _logger.LogWarning("ServiceBus not configured, using HTTP fallback for broadcast to {Target}", targetName);
                
                using var httpClient = new HttpClient();
                var fabricEndpoint = _config.FabricEndpoint ?? "https://fabric.korenet.cloud";
                
                var messageId = await GenerateMessageIdAsync(targetName, cancellationToken);
                var broadcastRequest = new
                {
                    target = targetName,
                    message_id = messageId,
                    payload = payload,
                    timestamp = DateTime.UtcNow.ToString("O")
                };
                
                var json = JsonSerializer.Serialize(broadcastRequest);
                var content = new StringContent(json, Encoding.UTF8, "application/json");
                
                var response = await httpClient.PostAsync($"{fabricEndpoint}/api/v1/broadcast/{targetName.ToLowerInvariant()}", content, cancellationToken);
                
                if (response.IsSuccessStatusCode)
                {
                    result.Success = true;
                    result.MessageId = messageId;
                }
                else
                {
                    result.Success = false;
                    result.ErrorMessage = $"HTTP broadcast failed: {response.StatusCode}";
                }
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

    private async Task<string> GenerateMessageIdAsync(string targetName, CancellationToken cancellationToken)
    {
        try
        {
            using var httpClient = new HttpClient();
            var response = await httpClient.PostAsync(
                $"https://id.korenet.cloud/api/v1/generate?prefix=MSG-{targetName}", null, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                var result = JsonSerializer.Deserialize<Dictionary<string, string>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                if (result != null && result.TryGetValue("koreId", out var koreId))
                {
                    return koreId;
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to generate message ID via KoreID service, using cryptographic fallback");
        }

        // Fallback: Generate cryptographically secure message ID
        var randomBytes = new byte[16];
        RandomNumberGenerator.Fill(randomBytes);
        return $"MSG-{targetName}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(randomBytes).ToUpperInvariant().Substring(0, 12)}";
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
