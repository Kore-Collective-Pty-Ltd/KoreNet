using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// KRPT Trigger Schema for Treasury Transfer Execute.
    /// Schema version: KRPT.TreasuryTransfer.Execute.v1
    /// </summary>
    public static class KRPTTreasuryTransferSchema
    {
        public const string SchemaVersion = "KRPT.TreasuryTransfer.Execute.v1";
        public const string SchemaNamespace = "korenet.krpt.treasury.transfer";

        /// <summary>
        /// JSON Schema for KRPT Treasury Transfer Execute trigger.
        /// </summary>
        public static readonly string JsonSchema = @"{
  ""$schema"": ""http://json-schema.org/draft-07/schema#"",
  ""$id"": ""https://korenet.cloud/schemas/krpt/treasury-transfer-execute-v1.json"",
  ""title"": ""KRPT.TreasuryTransfer.Execute.v1"",
  ""description"": ""KRPT trigger schema for treasury transfer execution via Sentinel"",
  ""type"": ""object"",
  ""required"": [""triggerType"", ""triggerId"", ""timestamp"", ""request"", ""lickSignature"", ""lickTimestamp"", ""signerId""],
  ""properties"": {
    ""triggerType"": {
      ""type"": ""string"",
      ""const"": ""KRPT.TreasuryTransfer.Execute.v1"",
      ""description"": ""The trigger type identifier""
    },
    ""triggerId"": {
      ""type"": ""string"",
      ""pattern"": ""^[A-Za-z0-9-]{32,64}$"",
      ""description"": ""Unique trigger identifier""
    },
    ""timestamp"": {
      ""type"": ""string"",
      ""format"": ""date-time"",
      ""description"": ""Trigger timestamp in ISO 8601 format""
    },
    ""request"": {
      ""$ref"": ""#/definitions/TreasuryTransferRequest""
    },
    ""lickSignature"": {
      ""type"": ""string"",
      ""minLength"": 64,
      ""description"": ""HMAC-SHA256 LICK signature""
    },
    ""lickTimestamp"": {
      ""type"": ""string"",
      ""description"": ""LICK signature timestamp (Unix epoch)""
    },
    ""signerId"": {
      ""type"": ""string"",
      ""description"": ""LICK signer identifier""
    },
    ""callbackUrl"": {
      ""type"": ""string"",
      ""format"": ""uri"",
      ""description"": ""Optional callback URL for execution receipt""
    },
    ""priority"": {
      ""type"": ""integer"",
      ""minimum"": 1,
      ""maximum"": 10,
      ""default"": 1,
      ""description"": ""Trigger priority (1=highest)""
    }
  },
  ""definitions"": {
    ""TreasuryTransferRequest"": {
      ""type"": ""object"",
      ""required"": [""issuingBankName"", ""issuingBankCountry"", ""issuingBankTreasuryAccountRef"", ""amount"", ""currency"", ""beneficiary"", ""referenceLine"", ""complianceTags""],
      ""properties"": {
        ""issuingBankName"": { ""type"": ""string"" },
        ""issuingBankCountry"": { ""type"": ""string"" },
        ""issuingBankTreasuryAccountRef"": { ""type"": ""string"" },
        ""railPreference"": { ""type"": ""string"", ""enum"": [""AUTO"", ""INTRABANK"", ""DOMESTIC"", ""SWIFT""] },
        ""amount"": { ""type"": ""number"", ""minimum"": 0.01 },
        ""currency"": { ""type"": ""string"", ""pattern"": ""^[A-Z]{3}$"" },
        ""valueDate"": { ""type"": ""string"", ""format"": ""date"" },
        ""beneficiary"": { ""$ref"": ""#/definitions/Beneficiary"" },
        ""referenceLine"": { ""type"": ""string"" },
        ""suspensiveConditions"": { ""$ref"": ""#/definitions/SuspensiveConditions"" },
        ""approvals"": { ""$ref"": ""#/definitions/Approvals"" },
        ""complianceTags"": { ""$ref"": ""#/definitions/ComplianceTags"" },
        ""executionProfile"": { ""type"": ""string"", ""enum"": [""STANDARD"", ""OMEGA_ULTRA"", ""CELESTIAL_QUANTUM""] }
      }
    },
    ""Beneficiary"": {
      ""type"": ""object"",
      ""required"": [""name"", ""bankName"", ""accountNumberOrIban""],
      ""properties"": {
        ""name"": { ""type"": ""string"" },
        ""bankName"": { ""type"": ""string"" },
        ""accountType"": { ""type"": ""string"" },
        ""accountNumberOrIban"": { ""type"": ""string"" },
        ""branchCodeOrSortCodeOrRouting"": { ""type"": ""string"" },
        ""branchName"": { ""type"": ""string"" },
        ""bankBicSwift"": { ""type"": ""string"" },
        ""beneficiaryCountry"": { ""type"": ""string"" },
        ""beneficiaryAddress"": { ""type"": ""string"" }
      }
    },
    ""SuspensiveConditions"": {
      ""type"": ""object"",
      ""properties"": {
        ""requireAccountConfirmation"": { ""type"": ""boolean"", ""default"": true },
        ""requireNameMatch"": { ""type"": ""boolean"", ""default"": true },
        ""allowPartial"": { ""type"": ""boolean"", ""default"": false },
        ""maxRetries"": { ""type"": ""integer"", ""default"": 3 }
      }
    },
    ""Approvals"": {
      ""type"": ""object"",
      ""properties"": {
        ""requiredApprovers"": { ""type"": ""integer"", ""default"": 2 },
        ""approverIds"": { ""type"": ""array"", ""items"": { ""type"": ""string"" } }
      }
    },
    ""ComplianceTags"": {
      ""type"": ""object"",
      ""required"": [""purposeOfPayment""],
      ""properties"": {
        ""purposeOfPayment"": { ""type"": ""string"" },
        ""invoiceOrCaseId"": { ""type"": ""string"" },
        ""kycReference"": { ""type"": ""string"" },
        ""amlScreeningRequired"": { ""type"": ""boolean"", ""default"": true }
      }
    }
  }
}";
    }

    /// <summary>
    /// Interface for Sentinel Treasury Transfer integration.
    /// </summary>
    public interface ISentinelTreasuryTransferService
    {
        Task<SentinelTriggerResult> ProcessTriggerAsync(
            KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default);

        Task<SentinelTriggerResult> ValidateTriggerAsync(
            KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default);

        Task NotifyExecutionReceiptAsync(
            TreasuryTransferExecutionReceipt receipt,
            string? callbackUrl,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Result from Sentinel trigger processing.
    /// </summary>
    public class SentinelTriggerResult
    {
        public bool Success { get; set; }
        public string TriggerId { get; set; } = string.Empty;
        public string? TransferId { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public TreasuryTransferExecutionReceipt? ExecutionReceipt { get; set; }
    }

    /// <summary>
    /// Sentinel Treasury Transfer Service implementation.
    /// Listens for KRPT triggers, validates LICK signatures, and calls the orchestrator.
    /// </summary>
    public class SentinelTreasuryTransferService : ISentinelTreasuryTransferService
    {
        private readonly ILogger<SentinelTreasuryTransferService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ITreasuryTransferOrchestrator _orchestrator;
        private readonly IUniversalLickService _lickService;
        private readonly IHttpClientFactory _httpClientFactory;

        public SentinelTreasuryTransferService(
            ILogger<SentinelTreasuryTransferService> logger,
            IAuditTrail auditTrail,
            ITreasuryTransferOrchestrator orchestrator,
            IUniversalLickService lickService,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _orchestrator = orchestrator;
            _lickService = lickService;
            _httpClientFactory = httpClientFactory;
        }

        public async Task<SentinelTriggerResult> ProcessTriggerAsync(
            KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default)
        {
            var result = new SentinelTriggerResult
            {
                TriggerId = trigger.TriggerId
            };

            try
            {
                _logger.LogInformation(
                    "SentinelTreasuryTransferService: Processing trigger {TriggerId}",
                    trigger.TriggerId);

                await _auditTrail.LogAsync("Sentinel.TreasuryTransfer.TriggerReceived", new
                {
                    trigger.TriggerId,
                    trigger.TriggerType,
                    trigger.SignerId,
                    trigger.Priority,
                    Timestamp = DateTime.UtcNow
                });

                // Validate trigger
                var validationResult = await ValidateTriggerAsync(trigger, ct);
                if (!validationResult.Success)
                {
                    return validationResult;
                }

                // Execute transfer via orchestrator
                var receipt = await _orchestrator.ProcessKRPTTriggerAsync(trigger, ct);

                result.Success = receipt.Success;
                result.TransferId = receipt.TransferId;
                result.ExecutionReceipt = receipt;

                if (!receipt.Success)
                {
                    result.ErrorMessage = receipt.ErrorMessage;
                }

                // Notify callback if provided
                if (!string.IsNullOrEmpty(trigger.CallbackUrl))
                {
                    await NotifyExecutionReceiptAsync(receipt, trigger.CallbackUrl, ct);
                }

                await _auditTrail.LogAsync("Sentinel.TreasuryTransfer.TriggerProcessed", new
                {
                    trigger.TriggerId,
                    result.TransferId,
                    result.Success,
                    ProcessedAt = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "SentinelTreasuryTransferService: Trigger {TriggerId} processed. Success: {Success}, TransferId: {TransferId}",
                    trigger.TriggerId, result.Success, result.TransferId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SentinelTreasuryTransferService: Failed to process trigger {TriggerId}",
                    trigger.TriggerId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.ErrorCode = "SENTINEL_PROCESSING_ERROR";

                await _auditTrail.LogAsync("Sentinel.TreasuryTransfer.TriggerFailed", new
                {
                    trigger.TriggerId,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }
        }

        public async Task<SentinelTriggerResult> ValidateTriggerAsync(
            KRPTTreasuryTransferTrigger trigger,
            CancellationToken ct = default)
        {
            var result = new SentinelTriggerResult
            {
                TriggerId = trigger.TriggerId
            };

            try
            {
                // Validate trigger type
                if (trigger.TriggerType != KRPTTreasuryTransferSchema.SchemaVersion)
                {
                    result.Success = false;
                    result.ErrorMessage = $"Invalid trigger type. Expected: {KRPTTreasuryTransferSchema.SchemaVersion}";
                    result.ErrorCode = "INVALID_TRIGGER_TYPE";
                    return result;
                }

                // Validate trigger ID
                if (string.IsNullOrWhiteSpace(trigger.TriggerId))
                {
                    result.Success = false;
                    result.ErrorMessage = "Trigger ID is required";
                    result.ErrorCode = "MISSING_TRIGGER_ID";
                    return result;
                }

                // Validate LICK signature
                var payload = JsonSerializer.Serialize(trigger.Request);
                var lickValidation = await _lickService.ValidateLickSignatureAsync(
                    payload, trigger.LickSignature, trigger.SignerId, ct);

                if (!lickValidation.IsValid)
                {
                    result.Success = false;
                    result.ErrorMessage = $"LICK signature validation failed: {lickValidation.ErrorMessage}";
                    result.ErrorCode = "LICK_VALIDATION_FAILED";

                    await _auditTrail.LogAsync("Sentinel.TreasuryTransfer.LickValidationFailed", new
                    {
                        trigger.TriggerId,
                        trigger.SignerId,
                        Reason = lickValidation.ErrorMessage,
                        Timestamp = DateTime.UtcNow
                    });

                    return result;
                }

                // Validate request
                if (trigger.Request == null)
                {
                    result.Success = false;
                    result.ErrorMessage = "Request payload is required";
                    result.ErrorCode = "MISSING_REQUEST";
                    return result;
                }

                result.Success = true;

                await _auditTrail.LogAsync("Sentinel.TreasuryTransfer.TriggerValidated", new
                {
                    trigger.TriggerId,
                    trigger.SignerId,
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SentinelTreasuryTransferService: Validation failed for trigger {TriggerId}",
                    trigger.TriggerId);

                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.ErrorCode = "VALIDATION_ERROR";
                return result;
            }
        }

        public async Task NotifyExecutionReceiptAsync(
            TreasuryTransferExecutionReceipt receipt,
            string? callbackUrl,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(callbackUrl))
            {
                return;
            }

            try
            {
                _logger.LogInformation(
                    "SentinelTreasuryTransferService: Sending execution receipt to callback {CallbackUrl}",
                    callbackUrl);

                var client = _httpClientFactory.CreateClient("SentinelCallback");
                var content = new StringContent(
                    JsonSerializer.Serialize(receipt),
                    System.Text.Encoding.UTF8,
                    "application/json");

                var response = await client.PostAsync(callbackUrl, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation(
                        "SentinelTreasuryTransferService: Callback notification sent successfully for {TransferId}",
                        receipt.TransferId);
                }
                else
                {
                    _logger.LogWarning(
                        "SentinelTreasuryTransferService: Callback notification failed for {TransferId}. Status: {StatusCode}",
                        receipt.TransferId, response.StatusCode);
                }

                await _auditTrail.LogAsync("Sentinel.TreasuryTransfer.CallbackNotified", new
                {
                    receipt.TransferId,
                    callbackUrl,
                    StatusCode = (int)response.StatusCode,
                    Timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "SentinelTreasuryTransferService: Failed to send callback notification for {TransferId}",
                    receipt.TransferId);
            }
        }
    }

    /// <summary>
    /// Sample KRPT trigger payloads for testing.
    /// </summary>
    public static class KRPTTreasuryTransferSamples
    {
        public static KRPTTreasuryTransferTrigger CreateStandardSample()
        {
            return new KRPTTreasuryTransferTrigger
            {
                TriggerType = KRPTTreasuryTransferSchema.SchemaVersion,
                TriggerId = $"KRPT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 48),
                Timestamp = DateTime.UtcNow,
                Request = new TreasuryTransferRequest
                {
                    IssuingBankName = "Standard Bank",
                    IssuingBankCountry = "ZA",
                    IssuingBankTreasuryAccountRef = "TREASURY-ZAR-001",
                    RailPreference = RailPreference.AUTO,
                    Amount = 1000000.00m,
                    Currency = "ZAR",
                    ValueDate = DateTime.UtcNow.Date,
                    Beneficiary = new TreasuryBeneficiary
                    {
                        Name = "Kore Collective Pty Ltd",
                        BankName = "Investec",
                        AccountType = "Current",
                        AccountNumberOrIban = "50023258486",
                        BranchCodeOrSortCodeOrRouting = "580105",
                        BankBicSwift = "IVESZAJJXXX",
                        BeneficiaryCountry = "ZA"
                    },
                    ReferenceLine = "Treasury Transfer - STANDARD Profile",
                    SuspensiveConditions = new SuspensiveConditions
                    {
                        RequireAccountConfirmation = true,
                        RequireNameMatch = true,
                        AllowPartial = false,
                        MaxRetries = 3
                    },
                    Approvals = new ApprovalRequirements
                    {
                        RequiredApprovers = 2
                    },
                    ComplianceTags = new ComplianceTags
                    {
                        PurposeOfPayment = "Treasury Management",
                        AmlScreeningRequired = true
                    },
                    ExecutionProfile = ExecutionProfile.STANDARD
                },
                LickSignature = string.Empty,  // No placeholder - must be signed with real LICK credentials
                LickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(),
                SignerId = "koreorchestrator",
                Priority = 1
            };
        }

        public static KRPTTreasuryTransferTrigger CreateOmegaUltraSample()
        {
            var sample = CreateStandardSample();
            sample.TriggerId = $"KRPT-OMEGA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 48);
            sample.Request.ExecutionProfile = ExecutionProfile.OMEGA_ULTRA;
            sample.Request.Amount = 10000000.00m;
            sample.Request.ReferenceLine = "Treasury Transfer - OMEGA_ULTRA Profile";
            sample.Request.Approvals.RequiredApprovers = 3;
            sample.Request.Approvals.ApproverIds = new List<string>
            {
                "general-benjii",
                "bw-maiden",
                "treasury-manager"
            };
            sample.SignerId = "koreorchestrator-omega";
            sample.Priority = 1;
            return sample;
        }

        public static KRPTTreasuryTransferTrigger CreateCelestialQuantumSample()
        {
            var sample = CreateStandardSample();
            sample.TriggerId = $"KRPT-CELESTIAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 48);
            sample.Request.ExecutionProfile = ExecutionProfile.CELESTIAL_QUANTUM;
            sample.Request.Amount = 100000000.00m;
            sample.Request.Currency = "USD";
            sample.Request.ReferenceLine = "Treasury Transfer - CELESTIAL_QUANTUM Profile";
            sample.Request.RailPreference = RailPreference.SWIFT;
            sample.Request.Beneficiary = new TreasuryBeneficiary
            {
                Name = "Kore Collective International",
                BankName = "JPMorgan Chase",
                AccountType = "Current",
                AccountNumberOrIban = "000000012345678",
                BankBicSwift = "CHASUS33",
                BeneficiaryCountry = "US",
                BeneficiaryAddress = "383 Madison Avenue, New York, NY 10179"
            };
            sample.Request.Approvals.RequiredApprovers = 4;
            sample.Request.Approvals.ApproverIds = new List<string>
            {
                "general-benjii",
                "bw-maiden",
                "treasury-manager",
                "compliance-officer"
            };
            sample.SignerId = "koreorchestrator-celestial";
            sample.Priority = 1;
            return sample;
        }
    }
}
