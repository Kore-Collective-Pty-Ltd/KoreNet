using System.Text.Json;
using Microsoft.Extensions.Logging;
using Common.Fabric.SettlementTruth;
using KoreISO20022.Module.Models;

namespace KoreISO20022.Module.Services;

public interface IISO20022OrchestrationService
{
    Task<ISO20022OrchestrationResult> OrchestrateISO20022PaymentAsync(ISO20022OrchestrationRequest request);
}

public class ISO20022OrchestrationService : IISO20022OrchestrationService
{
    private readonly ILogger<ISO20022OrchestrationService> _logger;
    private readonly IISO20022MappingService _mappingService;
    private readonly IDualLayerValidatorService _validatorService;
    private readonly IBridgeRelayService _bridgeRelayService;
    private readonly HttpClient _httpClient;

    public ISO20022OrchestrationService(
        ILogger<ISO20022OrchestrationService> logger,
        IISO20022MappingService mappingService,
        IDualLayerValidatorService validatorService,
        IBridgeRelayService bridgeRelayService,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _mappingService = mappingService;
        _validatorService = validatorService;
        _bridgeRelayService = bridgeRelayService;
        _httpClient = httpClientFactory.CreateClient("KoreOrchestrator");
    }

    public async Task<ISO20022OrchestrationResult> OrchestrateISO20022PaymentAsync(ISO20022OrchestrationRequest request)
    {
        var orchestrationId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        var startTime = DateTime.UtcNow;
        string? orchestrationExecutionId = null;

        // TRUTH CONTROL: payment-identity dedupe — the same orchestration
        // can never commit twice across retries, concurrent callers,
        // delayed callbacks or failover. The instruction hash binds txid,
        // UETR, amount, currency, accounts, message type, vault and escrow;
        // ambiguous outcomes are marked indeterminate and block resubmission
        // until resolved with evidence.
        var orchestrationIdentity = ISO20022TruthGuards.PaymentIdentityFor(request);
        var orchestrationGate = await ISO20022TruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(orchestrationIdentity, ISO20022TruthGuards.InstructionHashFor(request)),
            $"ISO20022-ORCH-{Guid.NewGuid():N}", "KOREISO20022-MODULE", CancellationToken.None);
        if (!orchestrationGate.Granted)
        {
            _logger.LogWarning(
                "ISO 20022 orchestration blocked for identity {Identity} by duplicate-execution guard: {Code} — {Detail}",
                orchestrationIdentity, orchestrationGate.Code, orchestrationGate.Detail);
            return new ISO20022OrchestrationResult
            {
                OrchestrationId = orchestrationId,
                Success = false,
                BitcoinTxId = request.BitcoinTxId,
                Uetr = request.Uetr,
                MessageType = request.MessageType,
                ErrorMessage = $"Duplicate execution blocked: {orchestrationGate.Code}",
                ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds,
                Timestamp = DateTime.UtcNow
            };
        }
        orchestrationExecutionId = orchestrationGate.ExecutionId!;

        try
        {
            _logger.LogInformation("Starting ISO 20022 orchestration {OrchestrationId} for TXID: {Txid}, UETR: {Uetr}",
                orchestrationId, request.BitcoinTxId, request.Uetr);

            var orchestratorRequest = new
            {
                requestId = orchestrationId,
                userId = "iso20022-bridge",
                level = "Military", // Military-grade security
                requiredPersonas = new[]
                {
                    "KorePulse",      // Health monitoring
                    "KoreID",         // Identity verification
                    "KoreGuard",      // Fraud detection
                    "KoreRouter",     // Optimal routing
                    "KoreSettlement", // Settlement processing
                    "Symbolic",       // Symbolic AI reasoning
                    "Passport",       // Cross-border compliance
                    "KoreNow"         // Real-time processing
                },
                parameters = new
                {
                    bitcoinTxId = request.BitcoinTxId,
                    uetr = request.Uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    senderAccount = request.SenderAccount,
                    receiverAccount = request.ReceiverAccount,
                    messageType = request.MessageType
                },
                enableCrossLevelIntegration = true,
                enableBlockchainIntegration = true,
                enableAIEnhancements = true,
                enableNVIDIAAcceleration = true,
                vaultId = request.VaultId,
                escrowContractAddress = request.EscrowContractAddress
            };

            HttpResponseMessage? orchestratorResponse = null;
            try
            {
                orchestratorResponse = await _httpClient.PostAsJsonAsync(
                    "http://koreorchestrator-module.korenet.svc.cluster.local:8080/api/orchestrator/execute",
                    orchestratorRequest);
                orchestratorResponse.EnsureSuccessStatusCode();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreOrchestrator not available, continuing with local validation");
            }

            string isoMessage;
            if (request.MessageType == "pacs.008")
            {
                isoMessage = await _mappingService.GeneratePACS008FromBitcoinTxAsync(
                    request.BitcoinTxId,
                    request.Uetr,
                    request.Amount,
                    request.Currency,
                    request.SenderAccount,
                    request.ReceiverAccount);
            }
            else if (request.MessageType == "pacs.002")
            {
                isoMessage = await _mappingService.GeneratePACS002AckAsync(
                    request.Uetr,
                    request.BitcoinTxId,
                    "ACCP"); // Accepted
            }
            else
            {
                throw new ArgumentException($"Unsupported message type: {request.MessageType}");
            }

            var validationResult = await _validatorService.ValidateBitcoinSwiftBridgeAsync(
                request.BitcoinTxId,
                request.Uetr,
                request.Amount,
                DateTime.UtcNow);

            if (!validationResult.Success)
            {
                await ISO20022TruthGuards.DuplicateExecutions.MarkFailedAsync(
                    orchestrationExecutionId, CancellationToken.None);
                return new ISO20022OrchestrationResult
                {
                    OrchestrationId = orchestrationId,
                    Success = false,
                    ErrorMessage = $"Dual-layer validation failed: {validationResult.ErrorMessage}",
                    ProcessingTimeMs = (DateTime.UtcNow - startTime).TotalMilliseconds
                };
            }

            var bridgeRequest = new BitcoinSwiftBridgeRequest
            {
                Txid = request.BitcoinTxId,
                Uetr = request.Uetr,
                SenderAccount = request.SenderAccount,
                ReceiverAccount = request.ReceiverAccount,
                Amount = request.Amount,
                Currency = request.Currency,
                Bridge = "BTC-FIAT",
                IsoMessage = new Models.ISO20022Message
                {
                    MsgType = request.MessageType,
                    EndToEndId = $"BTC-TXID-{request.BitcoinTxId}",
                    InstructingAgent = "BIC:BTCNODE",
                    InstructedAgent = "BIC:FIATBANK",
                    Amount = request.Amount,
                    Currency = request.Currency
                }
            };

            var bridgeResult = await _bridgeRelayService.ProcessBridgeTransferAsync(bridgeRequest);

            // TRUTH CONTROL: bridge-relay commit acceptance is TransportAck
            // evidence only — never rail settlement, beneficiary credit or
            // end-to-end completion. The result Success flag mirrors the
            // relay acknowledgement, a non-terminal commit status.
            if (bridgeResult.Success)
            {
                await ISO20022TruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.TransportAck, orchestrationIdentity, request.Amount,
                    request.Currency, "KOREISO20022-BRIDGE-RELAY",
                    bridgeResult.ProofHash ?? orchestrationId, orchestrationId,
                    request.Uetr, CancellationToken.None);
                await ISO20022TruthGuards.DuplicateExecutions.MarkCompletedAsync(
                    orchestrationExecutionId, bridgeResult.ProofHash ?? orchestrationId, CancellationToken.None);
            }
            else
            {
                await ISO20022TruthGuards.DuplicateExecutions.MarkFailedAsync(
                    orchestrationExecutionId, CancellationToken.None);
            }

            var auditHash = await _validatorService.GenerateUnifiedAuditHashAsync(
                request.BitcoinTxId,
                request.Uetr,
                request.Amount,
                DateTime.UtcNow);

            var duration = DateTime.UtcNow - startTime;

            return new ISO20022OrchestrationResult
            {
                OrchestrationId = orchestrationId,
                Success = bridgeResult.Success,
                BitcoinTxId = request.BitcoinTxId,
                Uetr = request.Uetr,
                ISO20022Message = isoMessage,
                MessageType = request.MessageType,
                ValidationState = bridgeResult.State,
                BitcoinValidation = ConvertToDict(bridgeResult.BitcoinValidation),
                SwiftValidation = ConvertToDict(bridgeResult.SwiftValidation),
                ProofHash = bridgeResult.ProofHash ?? string.Empty,
                AuditHash = auditHash,
                ProcessingTimeMs = duration.TotalMilliseconds,
                Timestamp = DateTime.UtcNow,
                OrchestratorInvoked = orchestratorResponse?.IsSuccessStatusCode ?? false
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ISO 20022 orchestration failed for {OrchestrationId}", orchestrationId);
            // TRUTH CONTROL: an exception after the bridge commit may be an
            // ambiguous outcome — mark indeterminate so resubmission is
            // blocked until resolved with evidence.
            if (orchestrationExecutionId is not null)
            {
                await ISO20022TruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    orchestrationExecutionId, CancellationToken.None);
            }
            throw;
        }
    }

    private static Dictionary<string, object> ConvertToDict(Models.BitcoinValidation? validation)
    {
        if (validation == null) return new Dictionary<string, object>(); // Production: empty dictionary return
        return new Dictionary<string, object>
        {
            ["txid"] = validation.Txid,
            ["confirmations"] = validation.Confirmations,
            ["confirmed"] = validation.Confirmed,
            ["merkleRoot"] = validation.MerkleRoot,
            ["validatedAt"] = validation.ValidatedAt
        };
    }

    private static Dictionary<string, object> ConvertToDict(Models.SwiftValidation? validation)
    {
        if (validation == null) return new Dictionary<string, object>(); // Production: empty dictionary return
        return new Dictionary<string, object>
        {
            ["uetr"] = validation.Uetr,
            ["ackReceived"] = validation.AckReceived,
            ["settlementStatus"] = validation.SettlementStatus,
            ["validatedAt"] = validation.ValidatedAt
        };
    }
}

public class ISO20022OrchestrationRequest
{
    public string BitcoinTxId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string SenderAccount { get; set; } = string.Empty;
    public string ReceiverAccount { get; set; } = string.Empty;
    public string MessageType { get; set; } = "pacs.008";
    public string? VaultId { get; set; }
    public string? EscrowContractAddress { get; set; }
}

public class ISO20022OrchestrationResult
{
    public string OrchestrationId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string BitcoinTxId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string ISO20022Message { get; set; } = string.Empty;
    public string MessageType { get; set; } = string.Empty;
    public string ValidationState { get; set; } = string.Empty;
    public Dictionary<string, object> BitcoinValidation { get; set; } = new();
    public Dictionary<string, object> SwiftValidation { get; set; } = new();
    public string ProofHash { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
    public double ProcessingTimeMs { get; set; }
    public DateTime Timestamp { get; set; }
    public bool OrchestratorInvoked { get; set; }
    public string? ErrorMessage { get; set; }
}
