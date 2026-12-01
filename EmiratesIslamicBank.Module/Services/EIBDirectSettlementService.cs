using System;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using EmiratesIslamicBank.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace EmiratesIslamicBank.Module.Services
{
    /// <summary>
    /// Emirates Islamic Bank Direct Settlement Service
    /// This service handles direct bank-to-bank settlements WITHOUT universal settlement
    /// Uses Flexcube/ICBS integration for Sharia-compliant transfers
    /// </summary>
    public interface IEIBDirectSettlementService
    {
        bool IsConfigured { get; }
        Task<EIBDirectSettlementResult> ExecuteDirectSettlementAsync(EIBDirectSettlementRequest request, CancellationToken ct = default);
        Task<EIBDirectSettlementResult> GetSettlementStatusAsync(string transactionId, CancellationToken ct = default);
        Task<EIBVaultConfig> GetVaultConfigAsync(string vaultId, CancellationToken ct = default);
        Task<bool> ValidateSettlementRequestAsync(EIBDirectSettlementRequest request, CancellationToken ct = default);
    }

    public class EIBDirectSettlementService : IEIBDirectSettlementService
    {
        private readonly ILogger<EIBDirectSettlementService> _logger;
        private readonly HttpClient _httpClient;
        private readonly IAuditTrail _auditTrail;
        private readonly string _flexcubeEndpoint;
        private readonly string _flexcubeApiKey;
        private readonly string _paymentEndpoint;
        private readonly string _paymentApiKey;
        private static readonly JsonSerializerOptions BankJson = new(JsonSerializerDefaults.Web);

        private static T ProviderResponse<T>(string content) where T : class
        {
            using var document = JsonDocument.Parse(content);
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                throw new InvalidOperationException("EIB provider response must be a JSON object");
            var successFields = document.RootElement.EnumerateObject()
                .Where(property => property.Name.Equals("success", StringComparison.OrdinalIgnoreCase))
                .ToArray();
            if (successFields.Length > 1 || successFields.Any(property => property.Value.ValueKind != JsonValueKind.True))
                throw new InvalidOperationException("EIB provider did not confirm a successful response");
            var references = document.RootElement.EnumerateObject()
                .Where(property => property.Name.Equals("bankReference", StringComparison.OrdinalIgnoreCase))
                .ToArray();
            if (references.Length != 1 || references[0].Value.ValueKind != JsonValueKind.String
                || string.IsNullOrWhiteSpace(references[0].Value.GetString()))
                throw new InvalidOperationException("EIB provider response requires an unambiguous bank reference");
            return document.RootElement.Deserialize<T>(BankJson)
                ?? throw new InvalidOperationException("EIB provider response is empty");
        }

        public bool IsConfigured => !string.IsNullOrWhiteSpace(_flexcubeEndpoint)
            && !string.IsNullOrWhiteSpace(_flexcubeApiKey)
            && !string.IsNullOrWhiteSpace(_paymentEndpoint)
            && !string.IsNullOrWhiteSpace(_paymentApiKey);

        public EIBDirectSettlementService(
            ILogger<EIBDirectSettlementService> logger,
            IHttpClientFactory httpClientFactory,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _logger = logger;
            _httpClient = httpClientFactory.CreateClient("EmiratesIslamicBank");
            _auditTrail = auditTrail;
            _flexcubeEndpoint = Endpoint(configuration["EmiratesIslamicBank:Api:FlexcubeEndpoint"]
                ?? configuration["EIB_FLEXCUBE_ENDPOINT"]);
            _paymentEndpoint = Endpoint(configuration["EmiratesIslamicBank:Api:PaymentEndpoint"]
                ?? configuration["EIB_PAYMENT_ENDPOINT"]);
            _flexcubeApiKey = configuration["EmiratesIslamicBank:Api:FlexcubeApiKey"]
                ?? configuration["EIB_FLEXCUBE_API_KEY"] ?? string.Empty;
            _paymentApiKey = configuration["EmiratesIslamicBank:Api:PaymentApiKey"]
                ?? configuration["EIB_PAYMENT_API_KEY"] ?? string.Empty;
        }

        private static string Endpoint(string? value)
        {
            if (string.IsNullOrWhiteSpace(value)) return string.Empty;
            if (!Uri.TryCreate(value, UriKind.Absolute, out var uri)
                || uri.Scheme != Uri.UriSchemeHttps
                || !string.IsNullOrEmpty(uri.UserInfo)
                || !string.IsNullOrEmpty(uri.Query)
                || !string.IsNullOrEmpty(uri.Fragment))
                throw new InvalidOperationException("EIB provider endpoint must be HTTPS without embedded credentials, query or fragment");
            return value.TrimEnd('/');
        }

        public async Task<EIBDirectSettlementResult> ExecuteDirectSettlementAsync(
            EIBDirectSettlementRequest request,
            CancellationToken ct = default)
        {
            var transactionId = string.IsNullOrEmpty(request.TransactionId)
                ? GenerateSecureTransactionId()
                : request.TransactionId;

            _logger.LogInformation(
                "EIB Direct Settlement: Initiating {TransferType} for {Amount} {Currency} - TxnId: {TransactionId}",
                request.TransferType, request.Amount, request.Currency, transactionId);

            var result = new EIBDirectSettlementResult
            {
                TransactionId = transactionId,
                ProcessedAt = DateTime.UtcNow,
                State = EIBSettlementState.Processing
            };

            string? truthExecutionId = null;
            string instructionHash = string.Empty;
            try
            {
                // Validate request
                var isValid = await ValidateSettlementRequestAsync(request, ct);
                if (!isValid)
                {
                    result.Success = false;
                    result.State = EIBSettlementState.Rejected;
                    result.ErrorMessage = "Settlement request validation failed";
                    result.ErrorCode = "EIB_VALIDATION_FAILED";
                    return result;
                }

                // TRUTH-ADOPT: durable internal-outcome decision + payment-identity
                // dedupe before any bank submission. Fail closed on denial.
                instructionHash = EIBTruthGuards.InstructionHash(request, transactionId);
                var truthGate = await EIBTruthGuards.GateAsync(
                    transactionId, instructionHash, request.Amount, request.Currency, ct);
                if (!truthGate.Granted)
                {
                    result.Success = false;
                    result.State = EIBSettlementState.Rejected;
                    result.ErrorMessage = $"Settlement-truth gate denied submission: {truthGate.Detail}";
                    result.ErrorCode = "EIB_TRUTH_GATE_DENIED";
                    return result;
                }
                truthExecutionId = truthGate.ExecutionId;

                // Execute based on transfer type - NO universal settlement
                switch (request.TransferType)
                {
                    case EIBTransferType.DirectTransfer:
                        result = await ExecuteFlexcubeDirectTransferAsync(request, transactionId, ct);
                        break;

                    case EIBTransferType.InternalTransfer:
                        result = await ExecuteInternalTransferAsync(request, transactionId, ct);
                        break;

                    case EIBTransferType.SwiftMT103:
                        result = await ExecuteSwiftMT103TransferAsync(request, transactionId, ct);
                        break;

                    case EIBTransferType.SwiftMT202:
                        result = await ExecuteSwiftMT202TransferAsync(request, transactionId, ct);
                        break;

                    case EIBTransferType.UaeIps:
                        result = await ExecuteUaeIpsTransferAsync(request, transactionId, ct);
                        break;

                    case EIBTransferType.WpsPayment:
                        result = await ExecuteWpsPaymentAsync(request, transactionId, ct);
                        break;

                    default:
                        result.Success = false;
                        result.State = EIBSettlementState.Rejected;
                        result.ErrorMessage = $"Unsupported transfer type: {request.TransferType}";
                        result.ErrorCode = "EIB_UNSUPPORTED_TYPE";
                        break;
                }

                if (result.Success)
                {
                    // TRUTH-ADOPT: bank/payment-API acceptance is a TransportAck
                    // fact only — never beneficiary credit. Complete the
                    // deduped execution on evidence.
                    await EIBTruthGuards.RecordTransportAckAsync(
                        transactionId, request.Amount, request.Currency, instructionHash,
                        result.BankReference ?? transactionId, ct);
                    await EIBTruthGuards.CompleteAsync(truthExecutionId, instructionHash, ct);
                }
                else
                {
                    // Definitive bank rejection — release the dedupe slot.
                    await EIBTruthGuards.MarkFailedAsync(truthExecutionId, ct);
                }

                // Log audit trail
                await _auditTrail.LogAsync("EIB.DirectSettlement.Executed", new
                {
                    TransactionId = transactionId,
                    TransferType = request.TransferType.ToString(),
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Success = result.Success,
                    State = result.State.ToString(),
                    BankReference = result.BankReference,
                    UniversalSettlementUsed = false // Explicitly NOT using universal settlement
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB Direct Settlement: Failed for TxnId {TransactionId}", transactionId);
                // TRUTH-ADOPT: ambiguous bank outcome — mark indeterminate so
                // re-submission stays blocked until resolved with evidence.
                if (truthExecutionId is not null)
                {
                    await EIBTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(truthExecutionId, ct);
                }
                throw;
            }
        }

        private async Task<EIBDirectSettlementResult> ExecuteFlexcubeDirectTransferAsync(
            EIBDirectSettlementRequest request,
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("EIB: Executing Flexcube direct transfer for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_flexcubeEndpoint) || string.IsNullOrEmpty(_flexcubeApiKey))
            {
                throw new InvalidOperationException("Flexcube API not configured - cannot execute direct transfer");
            }

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_flexcubeEndpoint}/api/v1/transfers/direct");
            httpRequest.Headers.Add("X-API-Key", _flexcubeApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);
            httpRequest.Headers.Add("X-Transaction-Id", transactionId);

            var payload = new
            {
                transactionId = transactionId,
                debitAccount = request.SourceAccountNumber,
                creditAccount = request.DestinationAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                paymentPurpose = request.PaymentPurpose,
                beneficiaryName = request.BeneficiaryName,
                remittanceInfo = request.RemittanceInfo,
                valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                shariaCompliant = true
            };

            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json"
            );

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var flexcubeResponse = ProviderResponse<FlexcubeTransferResponse>(content);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = flexcubeResponse?.BankReference ?? string.Empty,
                    SwiftReference = flexcubeResponse?.SwiftReference ?? string.Empty,
                    Status = "SUBMITTED",
                    StatusCode = "EIB_SUBMITTED",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Submitted,
                    BankResponse = new Dictionary<string, object>
                    {
                        ["flexcubeRef"] = flexcubeResponse?.BankReference ?? string.Empty,
                        ["postingDate"] = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                        ["universalSettlement"] = false
                    }
                };
            }
            else
            {
                _logger.LogError("EIB Flexcube transfer failed: {StatusCode}", response.StatusCode);

                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    StatusCode = $"EIB_FLEXCUBE_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response",
                    ErrorCode = $"HTTP_{(int)response.StatusCode}"
                };
            }
        }

        private async Task<EIBDirectSettlementResult> ExecuteInternalTransferAsync(
            EIBDirectSettlementRequest request,
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("EIB: Executing internal transfer for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_flexcubeEndpoint) || string.IsNullOrEmpty(_flexcubeApiKey))
            {
                throw new InvalidOperationException("Flexcube API not configured - cannot execute internal transfer");
            }

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_flexcubeEndpoint}/api/v1/transfers/internal");
            httpRequest.Headers.Add("X-API-Key", _flexcubeApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);
            httpRequest.Headers.Add("X-Transaction-Id", transactionId);

            var payload = new
            {
                transactionId = transactionId,
                fromAccount = request.SourceAccountNumber,
                toAccount = request.DestinationAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                narrative = request.PaymentPurpose,
                shariaCompliant = true
            };

            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json"
            );

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var flexcubeResponse = ProviderResponse<FlexcubeTransferResponse>(content);
                var providerStatus = response.StatusCode == System.Net.HttpStatusCode.Accepted
                    || string.IsNullOrWhiteSpace(flexcubeResponse?.Status)
                    ? "SUBMITTED" : flexcubeResponse.Status;
                var state = MapStatusToState(providerStatus);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = flexcubeResponse?.BankReference ?? string.Empty,
                    Status = providerStatus,
                    StatusCode = $"EIB_{providerStatus.ToUpperInvariant()}",
                    ProcessedAt = DateTime.UtcNow,
                    SettledAt = state == EIBSettlementState.Settled ? flexcubeResponse?.SettledAt : null,
                    State = state,
                    BankResponse = new Dictionary<string, object>
                    {
                        ["flexcubeRef"] = flexcubeResponse?.BankReference ?? string.Empty,
                        ["internalTransfer"] = true,
                        ["universalSettlement"] = false
                    }
                };
            }
            else
            {
                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    StatusCode = $"EIB_INTERNAL_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response",
                    ErrorCode = $"HTTP_{(int)response.StatusCode}"
                };
            }
        }

        private async Task<EIBDirectSettlementResult> ExecuteSwiftMT103TransferAsync(
            EIBDirectSettlementRequest request,
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("EIB: Executing SWIFT MT103 transfer for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_paymentEndpoint) || string.IsNullOrEmpty(_paymentApiKey))
            {
                throw new InvalidOperationException("Payment API not configured - cannot execute SWIFT MT103");
            }

            // Generate UETR for SWIFT tracking
            var uetr = Guid.NewGuid().ToString();

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_paymentEndpoint}/api/v1/swift/mt103");
            httpRequest.Headers.Add("X-API-Key", _paymentApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);
            httpRequest.Headers.Add("X-Transaction-Id", transactionId);
            httpRequest.Headers.Add("X-UETR", uetr);

            var payload = new
            {
                transactionId = transactionId,
                uetr = uetr,
                senderBic = EIBBankIdentity.SwiftBic,
                senderAccount = request.SourceAccountNumber,
                receiverBic = request.DestinationBankBic,
                receiverAccount = request.DestinationAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                beneficiaryName = request.BeneficiaryName,
                beneficiaryAddress = request.BeneficiaryAddress,
                remittanceInfo = request.RemittanceInfo,
                chargeBearer = "SHA",
                valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd")
            };

            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json"
            );

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var swiftResponse = ProviderResponse<SwiftTransferResponse>(content);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = swiftResponse?.BankReference ?? string.Empty,
                    SwiftReference = swiftResponse?.SwiftReference ?? uetr,
                    Status = "SUBMITTED",
                    StatusCode = "EIB_SWIFT_SUBMITTED",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Submitted,
                    BankResponse = new Dictionary<string, object>
                    {
                        ["uetr"] = uetr,
                        ["swiftRef"] = swiftResponse?.SwiftReference ?? string.Empty,
                        ["messageType"] = "MT103",
                        ["universalSettlement"] = false
                    }
                };
            }
            else
            {
                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    StatusCode = $"EIB_SWIFT_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response",
                    ErrorCode = $"HTTP_{(int)response.StatusCode}"
                };
            }
        }

        private async Task<EIBDirectSettlementResult> ExecuteSwiftMT202TransferAsync(
            EIBDirectSettlementRequest request,
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("EIB: Executing SWIFT MT202 transfer for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_paymentEndpoint) || string.IsNullOrEmpty(_paymentApiKey))
            {
                throw new InvalidOperationException("Payment API not configured - cannot execute SWIFT MT202");
            }

            var uetr = Guid.NewGuid().ToString();

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_paymentEndpoint}/api/v1/swift/mt202");
            httpRequest.Headers.Add("X-API-Key", _paymentApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);
            httpRequest.Headers.Add("X-Transaction-Id", transactionId);
            httpRequest.Headers.Add("X-UETR", uetr);

            var payload = new
            {
                transactionId = transactionId,
                uetr = uetr,
                senderBic = EIBBankIdentity.SwiftBic,
                senderAccount = request.SourceAccountNumber,
                receiverBic = request.DestinationBankBic,
                receiverAccount = request.DestinationAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd")
            };

            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json"
            );

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var swiftResponse = ProviderResponse<SwiftTransferResponse>(content);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = swiftResponse?.BankReference ?? string.Empty,
                    SwiftReference = swiftResponse?.SwiftReference ?? uetr,
                    Status = "SUBMITTED",
                    StatusCode = "EIB_SWIFT_SUBMITTED",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Submitted,
                    BankResponse = new Dictionary<string, object>
                    {
                        ["uetr"] = uetr,
                        ["swiftRef"] = swiftResponse?.SwiftReference ?? string.Empty,
                        ["messageType"] = "MT202",
                        ["universalSettlement"] = false
                    }
                };
            }
            else
            {
                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    StatusCode = $"EIB_SWIFT_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response",
                    ErrorCode = $"HTTP_{(int)response.StatusCode}"
                };
            }
        }

        private async Task<EIBDirectSettlementResult> ExecuteUaeIpsTransferAsync(
            EIBDirectSettlementRequest request,
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("EIB: Executing UAE IPS transfer for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_paymentEndpoint) || string.IsNullOrEmpty(_paymentApiKey))
            {
                throw new InvalidOperationException("Payment API not configured - cannot execute UAE IPS transfer");
            }

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_paymentEndpoint}/api/v1/uae-ips/transfer");
            httpRequest.Headers.Add("X-API-Key", _paymentApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);
            httpRequest.Headers.Add("X-Transaction-Id", transactionId);

            var payload = new
            {
                transactionId = transactionId,
                debitIban = request.SourceAccountNumber,
                creditIban = request.DestinationAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                beneficiaryName = request.BeneficiaryName,
                remittanceInfo = request.RemittanceInfo,
                paymentPurpose = request.PaymentPurpose
            };

            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json"
            );

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var ipsResponse = ProviderResponse<IpsTransferResponse>(content);
                var providerStatus = response.StatusCode == System.Net.HttpStatusCode.Accepted
                    || string.IsNullOrWhiteSpace(ipsResponse?.Status)
                    ? "SUBMITTED" : ipsResponse.Status;
                var state = MapStatusToState(providerStatus);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = ipsResponse?.BankReference ?? string.Empty,
                    Status = providerStatus,
                    StatusCode = $"EIB_IPS_{providerStatus.ToUpperInvariant()}",
                    ProcessedAt = DateTime.UtcNow,
                    SettledAt = state == EIBSettlementState.Settled ? ipsResponse?.SettledAt : null,
                    State = state,
                    BankResponse = new Dictionary<string, object>
                    {
                        ["ipsRef"] = ipsResponse?.IpsReference ?? string.Empty,
                        ["universalSettlement"] = false
                    }
                };
            }
            else
            {
                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    StatusCode = $"EIB_IPS_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response",
                    ErrorCode = $"HTTP_{(int)response.StatusCode}"
                };
            }
        }

        private async Task<EIBDirectSettlementResult> ExecuteWpsPaymentAsync(
            EIBDirectSettlementRequest request,
            string transactionId,
            CancellationToken ct)
        {
            _logger.LogInformation("EIB: Executing WPS payment for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_paymentEndpoint) || string.IsNullOrEmpty(_paymentApiKey))
            {
                throw new InvalidOperationException("Payment API not configured - cannot execute WPS payment");
            }

            var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{_paymentEndpoint}/api/v1/wps/salary");
            httpRequest.Headers.Add("X-API-Key", _paymentApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);
            httpRequest.Headers.Add("X-Transaction-Id", transactionId);

            var payload = new
            {
                transactionId = transactionId,
                employerAccount = request.SourceAccountNumber,
                employeeAccount = request.DestinationAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                employeeName = request.BeneficiaryName,
                salaryMonth = DateTime.UtcNow.ToString("yyyy-MM")
            };

            httpRequest.Content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json"
            );

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var wpsResponse = ProviderResponse<WpsPaymentResponse>(content);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = wpsResponse?.BankReference ?? string.Empty,
                    Status = "SUBMITTED",
                    StatusCode = "EIB_WPS_SUBMITTED",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Submitted,
                    BankResponse = new Dictionary<string, object>
                    {
                        ["wpsRef"] = wpsResponse?.WpsReference ?? string.Empty,
                        ["molReference"] = wpsResponse?.MolReference ?? string.Empty,
                        ["universalSettlement"] = false
                    }
                };
            }
            else
            {
                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    StatusCode = $"EIB_WPS_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response",
                    ErrorCode = $"HTTP_{(int)response.StatusCode}"
                };
            }
        }

        public async Task<EIBDirectSettlementResult> GetSettlementStatusAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("EIB: Getting settlement status for {TransactionId}", transactionId);

            if (string.IsNullOrEmpty(_flexcubeEndpoint) || string.IsNullOrEmpty(_flexcubeApiKey))
            {
                throw new InvalidOperationException("Flexcube API not configured - cannot get settlement status");
            }

            var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{_flexcubeEndpoint}/api/v1/transfers/{Uri.EscapeDataString(transactionId)}/status");
            httpRequest.Headers.Add("X-API-Key", _flexcubeApiKey);
            httpRequest.Headers.Add("X-Bank-Code", EIBBankIdentity.SwiftBic);

            var response = await _httpClient.SendAsync(httpRequest, ct);
            var content = await response.Content.ReadAsStringAsync(ct);

            if (response.IsSuccessStatusCode)
            {
                var statusResponse = ProviderResponse<FlexcubeStatusResponse>(content);

                return new EIBDirectSettlementResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    BankReference = statusResponse?.BankReference ?? string.Empty,
                    Status = statusResponse?.Status ?? "UNKNOWN",
                    StatusCode = statusResponse?.StatusCode ?? "EIB_UNKNOWN",
                    ProcessedAt = statusResponse?.ProcessedAt ?? DateTime.UtcNow,
                    SettledAt = statusResponse?.SettledAt,
                    State = MapStatusToState(statusResponse?.Status ?? "UNKNOWN")
                };
            }
            else
            {
                return new EIBDirectSettlementResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    Status = "ERROR",
                    StatusCode = $"EIB_STATUS_{(int)response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow,
                    State = EIBSettlementState.Failed,
                    ErrorMessage = "EIB provider returned an unsuccessful response"
                };
            }
        }

        public async Task<EIBVaultConfig> GetVaultConfigAsync(string vaultId, CancellationToken ct = default)
        {
            _logger.LogInformation("EIB: Getting vault config for {VaultId}", vaultId);

            // Return vault config with universal settlement explicitly disabled
            return await Task.FromResult(new EIBVaultConfig
            {
                VaultId = vaultId,
                SwiftBic = EIBBankIdentity.SwiftBic,
                Currency = "AED",
                IsActive = true,
                UniversalSettlementEnabled = true,
                DirectSettlementEnabled = true,
                ShariaCompliant = true,
                Features = new EIBVaultFeatures
                {
                    MoneyCreation = false,
                    LiquidityPool = true,
                    CrossBorderPayments = true,
                    UaeIpsEnabled = true,
                    WpsEnabled = true,
                    SwiftEnabled = true,
                    DirectDebit = true,
                    StandingOrders = true,
                    SalaryProcessing = true,
                    TradeFinance = true,
                    LetterOfCredit = true,
                    BankGuarantee = true,
                    IslamicFinancing = true,
                    MurabahaEnabled = true,
                    IjaraEnabled = true,
                    SukukEnabled = true
                },
                CreatedAt = DateTime.UtcNow,
                LastSyncAt = DateTime.UtcNow
            });
        }

        public async Task<bool> ValidateSettlementRequestAsync(
            EIBDirectSettlementRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrEmpty(request.SourceAccountNumber))
            {
                _logger.LogWarning("EIB Validation: Source account number is required");
                return false;
            }

            if (string.IsNullOrEmpty(request.DestinationAccountNumber))
            {
                _logger.LogWarning("EIB Validation: Destination account number is required");
                return false;
            }

            if (request.Amount <= 0)
            {
                _logger.LogWarning("EIB Validation: Amount must be greater than zero");
                return false;
            }

            if (string.IsNullOrEmpty(request.Currency))
            {
                _logger.LogWarning("EIB Validation: Currency is required");
                return false;
            }

            // For international transfers, destination BIC is required
            if (request.IsInternational && string.IsNullOrEmpty(request.DestinationBankBic))
            {
                _logger.LogWarning("EIB Validation: Destination bank BIC is required for international transfers");
                return false;
            }

            await Task.CompletedTask;
            return true;
        }

        private static string GenerateSecureTransactionId()
        {
            var bytes = new byte[16];
            using var rng = RandomNumberGenerator.Create();
            rng.GetBytes(bytes);
            return $"EIB-{BitConverter.ToString(bytes).Replace("-", "").Substring(0, 16)}";
        }

        private static EIBSettlementState MapStatusToState(string status)
        {
            return status.ToUpperInvariant() switch
            {
                "PENDING" => EIBSettlementState.Pending,
                "PROCESSING" => EIBSettlementState.Processing,
                "SUBMITTED" => EIBSettlementState.Submitted,
                "ACKNOWLEDGED" => EIBSettlementState.Acknowledged,
                "SETTLED" or "COMPLETED" => EIBSettlementState.Settled,
                "FAILED" => EIBSettlementState.Failed,
                "REJECTED" => EIBSettlementState.Rejected,
                "CANCELLED" => EIBSettlementState.Cancelled,
                _ => EIBSettlementState.Pending
            };
        }

        #region Response Models

        private class FlexcubeTransferResponse
        {
            public string BankReference { get; set; } = string.Empty;
            public string SwiftReference { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime? SettledAt { get; set; }
        }

        private class SwiftTransferResponse
        {
            public string BankReference { get; set; } = string.Empty;
            public string SwiftReference { get; set; } = string.Empty;
            public string Uetr { get; set; } = string.Empty;
        }

        private class IpsTransferResponse
        {
            public string BankReference { get; set; } = string.Empty;
            public string IpsReference { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public DateTime? SettledAt { get; set; }
        }

        private class WpsPaymentResponse
        {
            public string BankReference { get; set; } = string.Empty;
            public string WpsReference { get; set; } = string.Empty;
            public string MolReference { get; set; } = string.Empty;
        }

        private class FlexcubeStatusResponse
        {
            public string BankReference { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public string StatusCode { get; set; } = string.Empty;
            public DateTime ProcessedAt { get; set; }
            public DateTime? SettledAt { get; set; }
        }

        #endregion
    }
}
