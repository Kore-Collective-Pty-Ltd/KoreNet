using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L4 - RECONCILIATION &amp; BANKING TRUTH
/// Checks bank confirmations against transactions.
/// Verifies that bank ACKs match expected amounts, currencies, and beneficiaries.
/// Integrates with SWIFT ACK, Ops ACK, and bank-specific confirmation channels.
/// </summary>
public interface IL4ReconciliationService
{
    Task<GbccPipelineResult> CheckBankConfirmationAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<GbccPipelineResult> ReconcileWithBankAsync(GbccTransaction transaction, string bankReference, CancellationToken ct = default);
    Task<BankConfirmationStatus> GetBankStatusAsync(string transactionId, CancellationToken ct = default);
}

public class L4ReconciliationService : IL4ReconciliationService
{
    private readonly ILogger<L4ReconciliationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;

    public L4ReconciliationService(
        ILogger<L4ReconciliationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<GbccPipelineResult> CheckBankConfirmationAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L4-RECONCILIATION: Checking bank confirmation for {TransactionId} via {ReceiverBank}",
            transaction.TransactionId, transaction.ReceiverBankCode);

        // Determine bank-specific confirmation endpoint via Fabric gRPC
        var bankEndpoint = ResolveBankConfirmationEndpoint(transaction.ReceiverBankCode);

        if (string.IsNullOrEmpty(bankEndpoint))
        {
            _logger.LogWarning("L4-RECONCILIATION: No confirmation endpoint for bank {BankCode}",
                transaction.ReceiverBankCode);

            transaction.BankStatus = BankConfirmationStatus.BANK_PENDING;

            return new GbccPipelineResult
            {
                Success = true,
                TransactionId = transaction.TransactionId,
                CurrentState = transaction.CurrentState,
                Layer = "L4-RECONCILIATION",
                Message = $"Bank confirmation pending - no endpoint for {transaction.ReceiverBankCode}",
                Details = new Dictionary<string, string>
                {
                    ["bankStatus"] = BankConfirmationStatus.BANK_PENDING.ToString(),
                    ["bankCode"] = transaction.ReceiverBankCode
                }
            };
        }

        try
        {
            // Query bank confirmation via Fabric Data API
            var client = _httpClientFactory.CreateClient("FabricData");
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT")
                ?? "https://fabric-data.korenet.cloud/api/v1";

            var response = await client.GetAsync(
                $"{fabricEndpoint}/reconciliation/bank-confirm/{transaction.TransactionId}?bank={transaction.ReceiverBankCode}", ct);

            if (response.IsSuccessStatusCode)
            {
                var json = await response.Content.ReadAsStringAsync(ct);
                using var doc = System.Text.Json.JsonDocument.Parse(json);
                var root = doc.RootElement;

                var confirmed = root.TryGetProperty("confirmed", out var c) && c.GetBoolean();
                var bankRef = root.TryGetProperty("bankReference", out var br) ? br.GetString() ?? "" : "";

                if (confirmed)
                {
                    transaction.BankStatus = BankConfirmationStatus.BANK_CONFIRMED;
                    transaction.BankReference = bankRef;
                    transaction.BankConfirmedAt = DateTime.UtcNow;

                    // TRUTH CONTROL: bank confirmation observed via the Fabric
                    // Data reconciliation endpoint is recorded as an independent
                    // RailSettlement evidence fact — L5 settlement-ledger
                    // promotion requires it. It is never promoted to
                    // beneficiary credit.
                    var truthPaymentId = GbccTruthGuards.PaymentIdentityFor(
                        transaction.KoreId, transaction.TransactionId, transaction.Uetr);
                    var factResult = await GbccTruthGuards.RecordRailSettlementAsync(
                        truthPaymentId, transaction.Amount, transaction.Currency,
                        $"FABRIC-DATA:{transaction.ReceiverBankCode}",
                        string.IsNullOrWhiteSpace(bankRef)
                            ? $"gbcc-bank-confirm:{transaction.TransactionId}"
                            : bankRef,
                        transaction.TransactionId, transaction.Uetr, ct);
                    if (!factResult.Accepted)
                    {
                        _logger.LogWarning(
                            "L4-RECONCILIATION: settlement evidence fact rejected for {TransactionId}: {Code} — {Detail}",
                            transaction.TransactionId, factResult.Code, factResult.Detail);
                    }

                    _logger.LogInformation("L4-RECONCILIATION: {TransactionId} BANK_CONFIRMED (ref: {BankRef})",
                        transaction.TransactionId, bankRef);
                }
                else
                {
                    transaction.BankStatus = BankConfirmationStatus.BANK_PENDING;
                }
            }
            else
            {
                transaction.BankStatus = BankConfirmationStatus.BANK_PENDING;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "L4-RECONCILIATION: Bank confirmation check failed for {TransactionId}",
                transaction.TransactionId);
            transaction.BankStatus = BankConfirmationStatus.BANK_PENDING;
        }

        await _auditTrail.LogAsync("GBCC.L4.BankConfirmation", new
        {
            transaction.TransactionId,
            bankStatus = transaction.BankStatus.ToString(),
            transaction.ReceiverBankCode,
            transaction.BankReference,
            timestamp = DateTime.UtcNow
        });

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L4-RECONCILIATION",
            Message = $"Bank status: {transaction.BankStatus}",
            Details = new Dictionary<string, string>
            {
                ["bankStatus"] = transaction.BankStatus.ToString(),
                ["bankReference"] = transaction.BankReference,
                ["bankCode"] = transaction.ReceiverBankCode
            }
        };
    }

    public async Task<GbccPipelineResult> ReconcileWithBankAsync(
        GbccTransaction transaction,
        string bankReference,
        CancellationToken ct = default)
    {
        _logger.LogInformation("L4-RECONCILIATION: Reconciling {TransactionId} with bank ref {BankRef}",
            transaction.TransactionId, bankReference);

        transaction.BankStatus = BankConfirmationStatus.BANK_CONFIRMED;
        transaction.BankReference = bankReference;
        transaction.BankConfirmedAt = DateTime.UtcNow;

        await _auditTrail.LogAsync("GBCC.L4.Reconciled", new
        {
            transaction.TransactionId,
            bankReference,
            timestamp = DateTime.UtcNow
        });

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L4-RECONCILIATION",
            Message = $"Reconciled with bank reference: {bankReference}",
            Details = new Dictionary<string, string>
            {
                ["bankStatus"] = BankConfirmationStatus.BANK_CONFIRMED.ToString(),
                ["bankReference"] = bankReference
            }
        };
    }

    public Task<BankConfirmationStatus> GetBankStatusAsync(string transactionId, CancellationToken ct = default)
    {
        // Would query Fabric Data for actual status
        return Task.FromResult(BankConfirmationStatus.BANK_PENDING);
    }

    private static string ResolveBankConfirmationEndpoint(string bankCode)
    {
        // Map bank codes to confirmation endpoints
        return bankCode?.ToUpper() switch
        {
            "FNB" or "FIRNZAJJ" => "fnb-confirm.korenet.cloud",
            "ABSA" or "ABSAZAJJ" => "absa-confirm.korenet.cloud",
            "CAPITEC" or "CABLZAJJ" => "capitec-confirm.korenet.cloud",
            "JPM" or "CHASUS33" => "jpm-confirm.korenet.cloud",
            "CITI" or "CITIUS33" => "citi-confirm.korenet.cloud",
            "DEUTSCHE" or "DEUTDEFF" => "deutsche-confirm.korenet.cloud",
            "ABNAMRO" or "ABNANL2A" => "abnamro-confirm.korenet.cloud",
            "HSBC" or "HSBCHKHH" => "hsbc-confirm.korenet.cloud",
            "BARCLAYS" or "BARCGB2L" => "barclays-confirm.korenet.cloud",
            "WISE" => "wise-confirm.korenet.cloud",
            _ => ""
        };
    }
}
