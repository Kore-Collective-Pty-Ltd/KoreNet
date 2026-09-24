using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using InternationalReceptors.Module.Config;
using InternationalReceptors.Module.Models;
using Microsoft.Extensions.Logging;

namespace InternationalReceptors.Module.Services;

public interface IDebitedDeliveryService
{
    Task<DebitDeliveryResult> ExecuteDebitDeliveryAsync(DebitDeliveryRequest request);
    Task<DebitDeliveryResult> RetryDebitDeliveryAsync(string koreId, string debitReference);
    Task<DebitDeliveryResult> GetDeliveryStatusAsync(string koreId);
}

public class DebitedDeliveryService : IDebitedDeliveryService
{
    private readonly ILogger<DebitedDeliveryService> _logger;
    private readonly InternationalReceptorsConfig _config;

    public DebitedDeliveryService(
        ILogger<DebitedDeliveryService> logger,
        InternationalReceptorsConfig config)
    {
        _logger = logger;
        _config = config;
    }

    public async Task<DebitDeliveryResult> ExecuteDebitDeliveryAsync(DebitDeliveryRequest request)
    {
        _logger.LogInformation(
            "Executing debited delivery: KoreId={KoreId}, DebitAccount={Debit}, CreditAccount={Credit}, Amount={Amount} {Currency}, Rail={Rail}",
            request.KoreId, request.DebitAccount, request.CreditAccount, request.Amount, request.Currency, request.Rail);

        var debitRef = GenerateDebitReference(request.KoreId);

        var result = new DebitDeliveryResult
        {
            DebitReference = debitRef,
            DebitAccount = request.DebitAccount,
            CreditAccount = request.CreditAccount,
            Amount = request.Amount,
            Currency = request.Currency,
            SettlementRail = request.Rail,
            UetrTrace = request.Uetr ?? Guid.NewGuid().ToString("N")
        };

        var isHighValue = request.Amount >= _config.DebitDelivery.HighValueThresholdUsd;
        if (isHighValue && _config.DebitDelivery.HighValueRequiresMultiSig)
        {
            _logger.LogWarning(
                "HIGH VALUE debited delivery requires multi-sig: KoreId={KoreId}, Amount={Amount} {Currency}",
                request.KoreId, request.Amount, request.Currency);

            result.Executed = false;
            result.Status = "PENDING_MULTISIG";
            result.ExecutedAtUtc = DateTime.UtcNow;
            return result;
        }

        var retryCount = 0;
        var maxRetries = _config.DebitDelivery.MaxRetryAttempts;

        while (retryCount < maxRetries)
        {
            try
            {
                await ExecuteDebitAsync(request, debitRef);

                result.Executed = true;
                result.Status = "DELIVERED";
                result.ExecutedAtUtc = DateTime.UtcNow;

                _logger.LogInformation(
                    "Debited delivery EXECUTED: KoreId={KoreId}, DebitRef={DebitRef}, CreditAccount={Credit}",
                    request.KoreId, debitRef, request.CreditAccount);

                return result;
            }
            catch (Exception ex)
            {
                retryCount++;
                _logger.LogWarning(ex,
                    "Debited delivery attempt {Attempt}/{Max} failed: KoreId={KoreId}",
                    retryCount, maxRetries, request.KoreId);

                if (retryCount < maxRetries)
                {
                    await Task.Delay(_config.DebitDelivery.RetryDelayMs * retryCount);
                }
            }
        }

        result.Executed = false;
        result.Status = "FAILED_AFTER_RETRIES";
        result.ExecutedAtUtc = DateTime.UtcNow;

        _logger.LogError(
            "Debited delivery FAILED after {MaxRetries} retries: KoreId={KoreId}",
            maxRetries, request.KoreId);

        return result;
    }

    public async Task<DebitDeliveryResult> RetryDebitDeliveryAsync(string koreId, string debitReference)
    {
        _logger.LogInformation(
            "Retrying debited delivery: KoreId={KoreId}, DebitRef={DebitRef}",
            koreId, debitReference);

        return await Task.FromResult(new DebitDeliveryResult
        {
            DebitReference = debitReference,
            Status = "RETRY_QUEUED",
            ExecutedAtUtc = DateTime.UtcNow
        });
    }

    public async Task<DebitDeliveryResult> GetDeliveryStatusAsync(string koreId)
    {
        _logger.LogInformation("Checking delivery status: KoreId={KoreId}", koreId);

        return await Task.FromResult(new DebitDeliveryResult
        {
            Status = "UNKNOWN",
            ExecutedAtUtc = DateTime.UtcNow
        });
    }

    private async Task ExecuteDebitAsync(DebitDeliveryRequest request, string debitRef)
    {
        _logger.LogError(
            "No live debit rail is wired: refusing to report delivery. KoreId={KoreId}, DebitRef={DebitRef}, Rail={Rail}, Amount={Amount} {Currency}",
            request.KoreId, debitRef, request.Rail, request.Amount, request.Currency);

        await Task.CompletedTask;

        // Previously logged "Dispatching debit to Fabric.Data gRPC" and returned,
        // so the caller set Executed=true and Status=DELIVERED for money that never
        // moved. Task.CompletedTask cannot throw, which also made the retry loop's
        // failure path unreachable. Fail closed until a real dispatcher exists.
        throw new InvalidOperationException(
            $"No live debit rail is wired for {request.Rail}; debited delivery cannot be executed (DebitRef={debitRef})");
    }

    private static string GenerateDebitReference(string koreId)
    {
        var input = $"{koreId}|{DateTime.UtcNow:O}|{Guid.NewGuid():N}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return $"DBT-{Convert.ToHexString(hash)[..16].ToUpperInvariant()}";
    }
}
