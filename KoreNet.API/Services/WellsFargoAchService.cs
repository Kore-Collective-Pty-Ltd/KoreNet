using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class WellsFargoAchService : IWellsFargoAchService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<WellsFargoAchService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IULLBroadcastService _ullBroadcastService;
        private readonly IUniversalLickService _universalLickService;
        private readonly IEscrowEngineService _escrowEngineService;
        private readonly SecretClient _secretClient;
        private readonly string _baseUrl;

        private const string WF_SWIFT = "WFBIUS6SXXX";
        private const string WF_ROUTING = "121000248";
        private const string WF_VAULT_ID = "WELLSFARGO-INST-100B";

        public WellsFargoAchService(
            HttpClient httpClient,
            IConfiguration configuration,
            ILogger<WellsFargoAchService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IVaultHandler vaultHandler,
            IULLBroadcastService ullBroadcastService,
            IUniversalLickService universalLickService,
            IEscrowEngineService escrowEngineService,
            SecretClient? secretClient = null)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _ullBroadcastService = ullBroadcastService;
            _universalLickService = universalLickService;
            _escrowEngineService = escrowEngineService;

            var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
            _secretClient = secretClient ?? new SecretClient(new Uri(keyVaultUrl), global::Common.Fabric.Security.AzureCredentialFactory.Create());

            _baseUrl = _configuration["WellsFargoApi:BaseUrl"] ?? "https://api.wellsfargo.com";
        }

        private async Task<string> GetApiKeyAsync()
        {
            try
            {
                var secret = await _secretClient.GetSecretAsync("WELLSFARGO-ACH-API-KEY");
                return secret.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[WF-ACH] Failed to retrieve API key from Azure Key Vault, falling back to configuration");
                return _configuration["WellsFargoApi:ApiKey"]
                    ?? Environment.GetEnvironmentVariable("WELLSFARGO_API_KEY")
                    ?? throw new InvalidOperationException(
                        "Wells Fargo API Key not configured. Store as WELLSFARGO-ACH-API-KEY in Azure Key Vault, " +
                        "or set WellsFargoApi:ApiKey in configuration, or set WELLSFARGO_API_KEY environment variable.");
            }
        }

        private async Task<string> GetVaultSourceAccountAsync()
        {
            try
            {
                var secret = await _secretClient.GetSecretAsync("WELLSFARGO-VAULT-SOURCE-ACCOUNT");
                return secret.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[WF-ACH] Failed to retrieve vault source account from Azure Key Vault, falling back to configuration");
                return _configuration["WellsFargoApi:VaultSourceAccount"]
                    ?? Environment.GetEnvironmentVariable("WELLSFARGO_VAULT_SOURCE_ACCOUNT")
                    ?? throw new InvalidOperationException(
                        "Wells Fargo vault source account not configured. Store as WELLSFARGO-VAULT-SOURCE-ACCOUNT in Azure Key Vault, " +
                        "or set WellsFargoApi:VaultSourceAccount in configuration, or set WELLSFARGO_VAULT_SOURCE_ACCOUNT environment variable.");
            }
        }

        public async Task<WellsFargoAchDirectDebitResult> SubmitDirectDebitAsync(WellsFargoAchDirectDebitRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "[WF-ACH] Submitting direct debit: {Amount} {Currency} to {Beneficiary}",
                    request.Amount, request.Currency, request.BeneficiaryName);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();
                var uetr = Guid.NewGuid().ToString();
                var apiKey = await GetApiKeyAsync();

                // Generate LICK escrow signature for the payment
                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    request.VaultId ?? WF_VAULT_ID,
                    "WF_ACH_DIRECT_DEBIT",
                    "wells-fargo-ach-service"
                );

                // Build ACH direct debit payload per Wells Fargo API v2 spec
                var achPayload = new
                {
                    transferInformation = new
                    {
                        transferType = "DIRECT_DEBIT",
                        amount = new
                        {
                            value = request.Amount.ToString("F2"),
                            currency = request.Currency
                        },
                        settlementSpeed = request.SettlementSpeed,
                        transferDate = DateTime.UtcNow.ToString("yyyy-MM-dd")
                    },
                    debitAccount = new
                    {
                        accountNumber = request.SourceAccountNumber,
                        routingNumber = request.SourceRoutingNumber
                    },
                    creditAccount = new
                    {
                        accountNumber = request.BeneficiaryAccountNumber,
                        routingNumber = request.BeneficiaryRoutingNumber,
                        accountHolderName = request.BeneficiaryName
                    },
                    paymentDetails = new
                    {
                        remittanceInformation = request.RemittanceInfo ?? $"KoreNet Payment {operationKoreId}",
                        endToEndIdentification = uetr,
                        paymentReference = request.Reference ?? $"KORE-WF-{DateTime.UtcNow:yyyyMMdd}-{operationKoreId[..8]}"
                    }
                };

                var json = JsonSerializer.Serialize(achPayload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                // Set Wells Fargo API authentication headers
                var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/ach/v2/payments/direct-debits")
                {
                    Content = content
                };
                requestMessage.Headers.Add("Gateway-API-Key", apiKey);
                requestMessage.Headers.Add("X-Request-ID", Guid.NewGuid().ToString());
                requestMessage.Headers.Add("X-Correlation-ID", uetr);
                requestMessage.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

                var response = await _httpClient.SendAsync(requestMessage);

                var responseContent = await response.Content.ReadAsStringAsync();

                string paymentId;
                string traceNumber;
                string achBatchId;
                string status;

                if (response.IsSuccessStatusCode)
                {
                    var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    // A 2xx without a payment id, trace number or status is an
                    // ambiguous outcome, not an accepted payment. Synthesising
                    // WF-PAY-/WF-TRC- here produced a reference no bank issued and
                    // recorded it as ACCEPTED, so the caller could never tell a real
                    // ACH entry from one Wells Fargo never confirmed.
                    var bankPaymentId = responseJson.TryGetProperty("paymentId", out var pid) ? pid.GetString() : null;
                    var bankTraceNumber = responseJson.TryGetProperty("traceNumber", out var tn) ? tn.GetString() : null;
                    var bankStatus = responseJson.TryGetProperty("status", out var st) ? st.GetString() : null;

                    if (string.IsNullOrWhiteSpace(bankPaymentId)
                        || string.IsNullOrWhiteSpace(bankTraceNumber)
                        || string.IsNullOrWhiteSpace(bankStatus))
                    {
                        _logger.LogError(
                            "[WF-ACH] Direct debit response is incomplete: PaymentId={PaymentId}, TraceNumber={TraceNumber}, Status={Status}, Response={Response}",
                            bankPaymentId, bankTraceNumber, bankStatus, responseContent);

                        await _auditTrail.LogAsync("WellsFargoAchDirectDebitAmbiguous", new
                        {
                            operationKoreId,
                            statusCode = (int)response.StatusCode,
                            response = responseContent,
                            amount = request.Amount,
                            currency = request.Currency
                        });

                        return new WellsFargoAchDirectDebitResult
                        {
                            Success = false,
                            OperationKoreId = operationKoreId,
                            Error = "Wells Fargo ACH API returned success without a payment id, trace number and status; outcome is UNKNOWN and requires bank inquiry"
                        };
                    }

                    paymentId = bankPaymentId;
                    traceNumber = bankTraceNumber;
                    status = bankStatus;
                    achBatchId = responseJson.TryGetProperty("batchId", out var bid)
                        ? bid.GetString() ?? ""
                        : "";

                    _logger.LogInformation(
                        "[WF-ACH] Direct debit accepted: PaymentId={PaymentId}, TraceNumber={TraceNumber}",
                        paymentId, traceNumber);
                }
                else
                {
                    _logger.LogError(
                        "[WF-ACH] Direct debit rejected: StatusCode={StatusCode}, Response={Response}",
                        response.StatusCode, responseContent);

                    await _auditTrail.LogAsync("WellsFargoAchDirectDebitFailed", new
                    {
                        operationKoreId,
                        statusCode = (int)response.StatusCode,
                        error = responseContent,
                        amount = request.Amount,
                        currency = request.Currency
                    });

                    return new WellsFargoAchDirectDebitResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        Error = $"Wells Fargo ACH API returned {response.StatusCode}: {responseContent}"
                    };
                }

                // Broadcast to ULL
                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    request.VaultId ?? WF_VAULT_ID,
                    $"Wells Fargo ACH Direct Debit - {request.BeneficiaryName}",
                    new Dictionary<string, object>
                    {
                        ["paymentId"] = paymentId,
                        ["traceNumber"] = traceNumber,
                        ["uetr"] = uetr,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["beneficiaryName"] = request.BeneficiaryName,
                        ["beneficiaryAccount"] = request.BeneficiaryAccountNumber,
                        ["sourceAccount"] = request.SourceAccountNumber,
                        ["settlementSpeed"] = request.SettlementSpeed,
                        ["lickSignature"] = lickSignature.Signature,
                        ["rail"] = "ACH",
                        ["bank"] = "Wells Fargo"
                    }
                );

                await _auditTrail.LogAsync("WellsFargoAchDirectDebitSubmitted", new
                {
                    operationKoreId,
                    paymentId,
                    traceNumber,
                    uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceAccount = request.SourceAccountNumber,
                    beneficiaryAccount = request.BeneficiaryAccountNumber,
                    beneficiaryName = request.BeneficiaryName,
                    settlementSpeed = request.SettlementSpeed,
                    achBatchId,
                    status,
                    ullBroadcastId = ullBroadcast.BroadcastId
                });

                return new WellsFargoAchDirectDebitResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    PaymentId = paymentId,
                    Uetr = uetr,
                    TraceNumber = traceNumber,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceAccount = request.SourceAccountNumber,
                    BeneficiaryAccount = request.BeneficiaryAccountNumber,
                    BeneficiaryName = request.BeneficiaryName,
                    SettlementSpeed = request.SettlementSpeed,
                    AchBatchId = achBatchId,
                    LickSignature = lickSignature.Signature,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    Status = status,
                    ExecutedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[WF-ACH] Failed to submit direct debit");
                throw;
            }
        }

        public async Task<WellsFargoAchPaymentStatusResult> GetPaymentStatusAsync(WellsFargoAchPaymentStatusRequest request)
        {
            try
            {
                _logger.LogInformation("[WF-ACH] Querying payment status: {PaymentId}", request.PaymentId);

                var apiKey = await GetApiKeyAsync();

                var requestMessage = new HttpRequestMessage(HttpMethod.Get,
                    $"{_baseUrl}/ach/v2/payments/direct-debits/{request.PaymentId}");
                requestMessage.Headers.Add("Gateway-API-Key", apiKey);
                requestMessage.Headers.Add("X-Request-ID", Guid.NewGuid().ToString());
                requestMessage.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

                var response = await _httpClient.SendAsync(requestMessage);

                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return new WellsFargoAchPaymentStatusResult
                    {
                        Success = false,
                        PaymentId = request.PaymentId,
                        Error = $"Wells Fargo ACH API returned {response.StatusCode}: {responseContent}",
                        QueriedAt = DateTime.UtcNow
                    };
                }

                var responseJson = JsonSerializer.Deserialize<JsonElement>(responseContent);

                var status = responseJson.TryGetProperty("status", out var st)
                    ? st.GetString() ?? "UNKNOWN"
                    : "UNKNOWN";
                var settlementStatus = responseJson.TryGetProperty("settlementStatus", out var ss)
                    ? ss.GetString() ?? "PENDING"
                    : "PENDING";
                var traceNumber = responseJson.TryGetProperty("traceNumber", out var tn)
                    ? tn.GetString() ?? request.TraceNumber ?? ""
                    : request.TraceNumber ?? "";

                DateTime? settledAt = null;
                if (responseJson.TryGetProperty("settledAt", out var sa) && sa.ValueKind == JsonValueKind.String)
                {
                    if (DateTime.TryParse(sa.GetString(), out var parsed))
                        settledAt = parsed;
                }

                string? returnCode = null;
                string? returnReason = null;
                if (responseJson.TryGetProperty("returnCode", out var rc))
                    returnCode = rc.GetString();
                if (responseJson.TryGetProperty("returnReason", out var rr))
                    returnReason = rr.GetString();

                await _auditTrail.LogAsync("WellsFargoAchStatusQueried", new
                {
                    paymentId = request.PaymentId,
                    traceNumber,
                    status,
                    settlementStatus,
                    returnCode,
                    returnReason
                });

                return new WellsFargoAchPaymentStatusResult
                {
                    Success = true,
                    PaymentId = request.PaymentId,
                    TraceNumber = traceNumber,
                    Status = status,
                    SettlementStatus = settlementStatus,
                    SettledAt = settledAt,
                    ReturnCode = returnCode,
                    ReturnReason = returnReason,
                    QueriedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[WF-ACH] Failed to query payment status");
                throw;
            }
        }

        public async Task<WellsFargoAchBatchResult> SubmitBatchPaymentAsync(WellsFargoAchBatchRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "[WF-ACH] Submitting batch payment: {ItemCount} items, Description={Description}",
                    request.Items.Count, request.BatchDescription);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();
                var itemResults = new List<WellsFargoAchDirectDebitResult>();
                decimal totalAmount = 0m;

                foreach (var item in request.Items)
                {
                    var itemResult = await SubmitDirectDebitAsync(new WellsFargoAchDirectDebitRequest
                    {
                        SourceAccountNumber = request.SourceAccountNumber,
                        SourceRoutingNumber = request.SourceRoutingNumber,
                        BeneficiaryName = item.BeneficiaryName,
                        BeneficiaryAccountNumber = item.BeneficiaryAccountNumber,
                        BeneficiaryRoutingNumber = item.BeneficiaryRoutingNumber,
                        Amount = item.Amount,
                        Currency = "USD",
                        Reference = item.Reference,
                        SettlementSpeed = request.SettlementSpeed
                    });

                    itemResults.Add(itemResult);
                    if (itemResult.Success)
                        totalAmount += item.Amount;
                }

                var lickSignature = await _universalLickService.GenerateEscrowSignatureAsync(
                    WF_VAULT_ID,
                    "WF_ACH_BATCH",
                    "wells-fargo-ach-service"
                );

                var ullBroadcast = await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    WF_VAULT_ID,
                    $"Wells Fargo ACH Batch - {request.BatchDescription}",
                    new Dictionary<string, object>
                    {
                        ["batchDescription"] = request.BatchDescription,
                        ["totalItems"] = request.Items.Count,
                        ["totalAmount"] = totalAmount,
                        ["successCount"] = itemResults.FindAll(r => r.Success).Count,
                        ["failCount"] = itemResults.FindAll(r => !r.Success).Count,
                        ["lickSignature"] = lickSignature.Signature,
                        ["rail"] = "ACH",
                        ["bank"] = "Wells Fargo"
                    }
                );

                var batchId = $"WF-BATCH-{DateTime.UtcNow:yyyyMMddHHmmss}-{operationKoreId[..8]}";

                await _auditTrail.LogAsync("WellsFargoAchBatchSubmitted", new
                {
                    operationKoreId,
                    batchId,
                    totalItems = request.Items.Count,
                    totalAmount,
                    successCount = itemResults.FindAll(r => r.Success).Count,
                    failCount = itemResults.FindAll(r => !r.Success).Count,
                    ullBroadcastId = ullBroadcast.BroadcastId
                });

                return new WellsFargoAchBatchResult
                {
                    Success = itemResults.Exists(r => r.Success),
                    OperationKoreId = operationKoreId,
                    BatchId = batchId,
                    TotalItems = request.Items.Count,
                    TotalAmount = totalAmount,
                    Currency = "USD",
                    Status = itemResults.TrueForAll(r => r.Success) ? "ALL_ACCEPTED" : itemResults.Exists(r => r.Success) ? "PARTIAL" : "ALL_FAILED",
                    ItemResults = itemResults,
                    LickSignature = lickSignature.Signature,
                    UllBroadcastId = ullBroadcast.BroadcastId,
                    SubmittedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[WF-ACH] Failed to submit batch payment");
                throw;
            }
        }

        public async Task<WellsFargoVaultToAccountResult> TransferVaultToAccountAsync(WellsFargoVaultToAccountRequest request)
        {
            try
            {
                var sourceVaultId = _configuration["WellsFargoApi:VaultSourceVaultId"];
                if (string.IsNullOrWhiteSpace(sourceVaultId)
                    || !string.Equals(sourceVaultId, request.VaultId, StringComparison.Ordinal))
                    throw new InvalidOperationException("Requested vault is not bound to the Wells Fargo source account");
                var sourceAccount = await GetVaultSourceAccountAsync();
                if (string.IsNullOrWhiteSpace(sourceAccount))
                    throw new InvalidOperationException("Wells Fargo source account is empty");

                _logger.LogInformation(
                    "[WF-ACH] Vault-to-Account transfer: VaultId={VaultId}, Amount={Amount} {Currency}, Beneficiary={Beneficiary}",
                    request.VaultId, request.Amount, request.Currency, request.BeneficiaryName);

                var operationKoreId = _koreIdService.GenerateEntityKoreId();

                // Create escrow for the vault-to-account transfer
                var escrowRequest = new EscrowCreationRequest
                {
                    VaultId = request.VaultId,
                    CounterpartyId = request.BeneficiaryName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Purpose = "WF_ACH_VAULT_TO_ACCOUNT",
                    ExpiryDate = DateTime.UtcNow.AddDays(30),
                    Metadata = new Dictionary<string, object>
                    {
                        ["beneficiaryAccount"] = request.BeneficiaryAccountNumber,
                        ["beneficiaryRouting"] = request.BeneficiaryRoutingNumber,
                        ["settlementSpeed"] = request.SettlementSpeed,
                        ["rail"] = "ACH"
                    }
                };

                var escrowResult = await _escrowEngineService.CreateEscrowAsync(escrowRequest);

                if (!escrowResult.Success)
                {
                    _logger.LogError("[WF-ACH] Failed to create escrow for vault-to-account transfer: {Errors}",
                        string.Join(", ", escrowResult.Errors));
                    return new WellsFargoVaultToAccountResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        VaultId = request.VaultId,
                        Error = $"Escrow creation failed: {string.Join(", ", escrowResult.Errors)}"
                    };
                }

                // Submit ACH direct debit via Wells Fargo API
                var achResult = await SubmitDirectDebitAsync(new WellsFargoAchDirectDebitRequest
                {
                    SourceAccountNumber = sourceAccount,
                    SourceRoutingNumber = WF_ROUTING,
                    BeneficiaryName = request.BeneficiaryName,
                    BeneficiaryAccountNumber = request.BeneficiaryAccountNumber,
                    BeneficiaryRoutingNumber = request.BeneficiaryRoutingNumber,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    RemittanceInfo = request.RemittanceInfo,
                    VaultId = request.VaultId,
                    SettlementSpeed = request.SettlementSpeed
                });

                if (!achResult.Success)
                {
                    await _auditTrail.LogAsync("WellsFargoVaultToAccountReconciliationRequired", new
                    {
                        correlationId = operationKoreId,
                        escrowId = escrowResult.EscrowId,
                        status = "UNKNOWN",
                        escrowRetained = true
                    });

                    return new WellsFargoVaultToAccountResult
                    {
                        Success = false,
                        OperationKoreId = operationKoreId,
                        VaultId = request.VaultId,
                        EscrowId = escrowResult.EscrowId,
                        Status = "UNKNOWN",
                        Error = achResult.Error
                    };
                }

                var uetr = achResult.Uetr;
                await _auditTrail.LogAsync("WellsFargoVaultToAccountCompleted", new
                {
                    operationKoreId,
                    vaultId = request.VaultId,
                    paymentId = achResult.PaymentId,
                    traceNumber = achResult.TraceNumber,
                    uetr,
                    escrowId = escrowResult.EscrowId,
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryName = request.BeneficiaryName,
                    beneficiaryAccount = request.BeneficiaryAccountNumber
                });

                return new WellsFargoVaultToAccountResult
                {
                    Success = true,
                    OperationKoreId = operationKoreId,
                    PaymentId = achResult.PaymentId,
                    Uetr = uetr,
                    TraceNumber = achResult.TraceNumber,
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryAccount = request.BeneficiaryAccountNumber,
                    BeneficiaryName = request.BeneficiaryName,
                    EscrowId = escrowResult.EscrowId,
                    Status = achResult.Status,
                    LickSignature = achResult.LickSignature,
                    UllBroadcastId = achResult.UllBroadcastId,
                    ExecutedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[WF-ACH] Failed vault-to-account transfer");
                throw;
            }
        }

        public async Task HandleWebhookAsync(WellsFargoAchWebhookPayload payload)
        {
            _logger.LogInformation(
                "[WF-ACH-WEBHOOK] Received webhook: PaymentId={PaymentId}, Status={Status}, TraceNumber={TraceNumber}",
                payload.PaymentId, payload.Status, payload.TraceNumber);

            await _auditTrail.LogAsync("WellsFargoAchWebhookReceived", new
            {
                paymentId = payload.PaymentId,
                traceNumber = payload.TraceNumber,
                status = payload.Status,
                returnCode = payload.ReturnCode,
                returnReason = payload.ReturnReason,
                eventTimestamp = payload.EventTimestamp,
                batchId = payload.BatchId
            });

            // Update escrow smart contract state based on bank webhook status
            if (payload.Status == "SETTLED" || payload.Status == "COMPLETED")
            {
                _logger.LogInformation(
                    "[WF-ACH-WEBHOOK] Payment settled: {PaymentId}, broadcasting to ULL",
                    payload.PaymentId);

                await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    WF_VAULT_ID,
                    $"Wells Fargo ACH Settlement Confirmation - {payload.PaymentId}",
                    new Dictionary<string, object>
                    {
                        ["paymentId"] = payload.PaymentId,
                        ["traceNumber"] = payload.TraceNumber,
                        ["status"] = payload.Status,
                        ["settledAt"] = payload.EventTimestamp,
                        ["rail"] = "ACH",
                        ["bank"] = "Wells Fargo",
                        ["event"] = "SETTLEMENT_CONFIRMED"
                    }
                );
            }
            else if (payload.Status == "RETURNED")
            {
                _logger.LogWarning(
                    "[WF-ACH-WEBHOOK] Payment returned: {PaymentId}, ReturnCode={ReturnCode}, Reason={Reason}",
                    payload.PaymentId, payload.ReturnCode, payload.ReturnReason);

                await _ullBroadcastService.BroadcastAccountRegistrationAsync(
                    WF_VAULT_ID,
                    $"Wells Fargo ACH Return - {payload.PaymentId}",
                    new Dictionary<string, object>
                    {
                        ["paymentId"] = payload.PaymentId,
                        ["traceNumber"] = payload.TraceNumber,
                        ["status"] = payload.Status,
                        ["returnCode"] = payload.ReturnCode ?? "UNKNOWN",
                        ["returnReason"] = payload.ReturnReason ?? "UNKNOWN",
                        ["eventTimestamp"] = payload.EventTimestamp,
                        ["rail"] = "ACH",
                        ["bank"] = "Wells Fargo",
                        ["event"] = "PAYMENT_RETURNED"
                    }
                );
            }
        }

        public async Task<bool> ValidateAccountAsync(string accountNumber, string routingNumber)
        {
            try
            {
                _logger.LogInformation("[WF-ACH] Validating account: {RoutingNumber}", routingNumber);

                var apiKey = await GetApiKeyAsync();
                var requestMessage = new HttpRequestMessage(HttpMethod.Get,
                    $"{_baseUrl}/ach/v2/accounts/validate?accountNumber={accountNumber}&routingNumber={routingNumber}");
                requestMessage.Headers.Add("Gateway-API-Key", apiKey);
                requestMessage.Headers.Add("X-Request-ID", Guid.NewGuid().ToString());
                requestMessage.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

                var response = await _httpClient.SendAsync(requestMessage);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[WF-ACH] Account validation failed");
                return false;
            }
        }

        public async Task<bool> ReturnPaymentAsync(string paymentId, string returnReasonCode)
        {
            try
            {
                _logger.LogInformation("[WF-ACH] Returning payment: {PaymentId}, Reason: {ReasonCode}", paymentId, returnReasonCode);

                var apiKey = await GetApiKeyAsync();
                var payload = new { paymentId, returnReasonCode };
                var json = JsonSerializer.Serialize(payload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var requestMessage = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/ach/v2/payments/{paymentId}/return")
                {
                    Content = content
                };
                requestMessage.Headers.Add("Gateway-API-Key", apiKey);
                requestMessage.Headers.Add("X-Request-ID", Guid.NewGuid().ToString());
                requestMessage.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

                var response = await _httpClient.SendAsync(requestMessage);

                await _auditTrail.LogAsync("WellsFargoAchPaymentReturned", new
                {
                    paymentId,
                    returnReasonCode,
                    success = response.IsSuccessStatusCode
                });

                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[WF-ACH] Payment return failed for {PaymentId}", paymentId);
                return false;
            }
        }
    }
}
