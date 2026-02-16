using KoreNet.API.Models.ISO20022;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Xml.Serialization;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IISO20022OrchestratorService
    {
        Task<ISO20022PaymentResponse> ProcessPaymentAsync(ISO20022PaymentRequest request);
        Task<string> GeneratePain001XmlAsync(ISO20022PaymentRequest request);
        Task<string> GeneratePacs008XmlAsync(ISO20022PaymentRequest request);
    }

    public class ISO20022OrchestratorService : IISO20022OrchestratorService
    {
        private readonly ILogger<ISO20022OrchestratorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IISO20022ValidationService _validationService;
        private readonly IISO20022DataEnrichmentService _enrichmentService;
        private readonly ISwiftGpiTrackerService _gpiTrackerService;
        private readonly ISwiftErrorMapperService _errorMapperService;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;

        public ISO20022OrchestratorService(
            ILogger<ISO20022OrchestratorService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IISO20022ValidationService validationService,
            IISO20022DataEnrichmentService enrichmentService,
            ISwiftGpiTrackerService gpiTrackerService,
            ISwiftErrorMapperService errorMapperService,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _validationService = validationService;
            _enrichmentService = enrichmentService;
            _gpiTrackerService = gpiTrackerService;
            _errorMapperService = errorMapperService;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
        }

        public async Task<ISO20022PaymentResponse> ProcessPaymentAsync(ISO20022PaymentRequest request)
        {
            var response = new ISO20022PaymentResponse
            {
                Success = false,
                MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransactionId = _koreIdService.GenerateTransactionKoreId()
            };

            try
            {
                _logger.LogInformation("Starting ISO 20022 payment processing for EndToEndId: {EndToEndId}", request.EndToEndId);

                _logger.LogInformation("Step 1: Validating payment request");
                var validationResult = await _validationService.ValidatePaymentRequestAsync(request);

                response.ValidationResults = new Dictionary<string, string>
                {
                    { "IsValid", validationResult.IsValid.ToString() },
                    { "ErrorCount", validationResult.Errors.Count.ToString() },
                    { "WarningCount", validationResult.Warnings.Count.ToString() }
                };

                if (!validationResult.IsValid)
                {
                    response.Error = $"Validation failed: {string.Join("; ", validationResult.Errors)}";
                    response.Status = "VALIDATION_FAILED";

                    await _auditTrail.LogAsync("ISO20022ValidationFailed", new
                    {
                        transactionId = response.TransactionId,
                        endToEndId = request.EndToEndId,
                        errors = validationResult.Errors,
                        warnings = validationResult.Warnings
                    });

                    return response;
                }

                response.UETR = request.UETR ?? string.Empty;

                _logger.LogInformation("Step 2: Enriching payment data");
                var enrichmentResult = await _enrichmentService.EnrichPaymentDataAsync(request);

                response.EnrichmentResults = enrichmentResult.EnrichedFields;

                if (!enrichmentResult.Success)
                {
                    _logger.LogWarning("Data enrichment encountered issues: {Error}", enrichmentResult.Error);
                }

                _logger.LogInformation("Step 3: Generating ISO 20022 XML messages");
                
                string pain001Xml;
                string pacs008Xml;

                try
                {
                    pain001Xml = await GeneratePain001XmlAsync(request);
                    pacs008Xml = await GeneratePacs008XmlAsync(request);

                    _logger.LogInformation("Generated pain.001 XML ({Length} bytes)", pain001Xml.Length);
                    _logger.LogInformation("Generated pacs.008 XML ({Length} bytes)", pacs008Xml.Length);
                }
                catch (Exception ex)
                {
                    response.Error = $"XML generation failed: {ex.Message}";
                    response.Status = "XML_GENERATION_FAILED";
                    _logger.LogError(ex, "Failed to generate ISO 20022 XML messages");
                    return response;
                }

                _logger.LogInformation("Step 4: Transmitting to SWIFT network");
                
                var transmissionResult = await TransmitToSwiftNetworkAsync(pacs008Xml, request);

                if (!transmissionResult.Success)
                {
                    response.Error = $"SWIFT transmission failed: {transmissionResult.Error}";
                    response.Status = "TRANSMISSION_FAILED";

                    if (!string.IsNullOrWhiteSpace(transmissionResult.ErrorCode))
                    {
                        var errorMapping = _errorMapperService.GetErrorMapping(transmissionResult.ErrorCode);
                        if (errorMapping != null)
                        {
                            response.Error += $"\n\n{_errorMapperService.GetActionableGuidance(transmissionResult.ErrorCode)}";
                            response.ValidationResults["ErrorGuidance"] = errorMapping.InternalAction;
                            response.ValidationResults["IsRetryable"] = errorMapping.IsRetryable.ToString();
                        }
                    }

                    await _auditTrail.LogAsync("ISO20022TransmissionFailed", new
                    {
                        transactionId = response.TransactionId,
                        uetr = response.UETR,
                        errorCode = transmissionResult.ErrorCode,
                        error = transmissionResult.Error
                    });

                    return response;
                }

                response.Status = "TRANSMITTED";

                _logger.LogInformation("Step 5: Enabling SWIFT gpi tracking for UETR: {UETR}", response.UETR);

                var callbackUrl = _configuration["SwiftGpi:CallbackUrl"];
                if (!string.IsNullOrWhiteSpace(callbackUrl))
                {
                    var callbackRegistered = await _gpiTrackerService.RegisterCallbackAsync(response.UETR, callbackUrl);
                    if (callbackRegistered)
                    {
                        _logger.LogInformation("Registered gpi callback for UETR: {UETR}", response.UETR);
                    }
                }

                var trackingInfo = await _gpiTrackerService.TrackPaymentAsync(response.UETR);
                if (trackingInfo != null)
                {
                    response.GpiTracking = trackingInfo;
                    response.Status = trackingInfo.Status;
                }

                _logger.LogInformation("Step 6: Updating ledger and dashboard");
                await UpdateLedgerAsync(request, response);

                response.Success = true;

                await _auditTrail.LogAsync("ISO20022PaymentProcessed", new
                {
                    transactionId = response.TransactionId,
                    messageId = response.MessageId,
                    uetr = response.UETR,
                    endToEndId = request.EndToEndId,
                    amount = request.Amount,
                    currency = request.Currency,
                    status = response.Status,
                    enrichedFieldCount = response.EnrichmentResults.Count
                });

                _logger.LogInformation("ISO 20022 payment processing completed successfully for UETR: {UETR}", response.UETR);

                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing ISO 20022 payment");
                response.Error = $"Processing error: {ex.Message}";
                response.Status = "PROCESSING_ERROR";
                return response;
            }
        }

        public async Task<string> GeneratePain001XmlAsync(ISO20022PaymentRequest request)
        {
            await Task.CompletedTask; // Production: async operation completed

            var document = new Pain001Document
            {
                CustomerCreditTransferInitiation = new CustomerCreditTransferInitiation
                {
                    GroupHeader = new GroupHeader
                    {
                        MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        CreationDateTime = DateTime.UtcNow,
                        NumberOfTransactions = "1",
                        ControlSum = request.Amount,
                        InitiatingParty = new PartyIdentification
                        {
                            Name = request.Debtor.Name,
                            PostalAddress = new PostalAddress
                            {
                                Country = request.Debtor.Country,
                                AddressLines = new List<string>()
                            }
                        }
                    },
                    PaymentInstructions = new List<PaymentInstruction>
                    {
                        new PaymentInstruction
                        {
                            PaymentInformationId = request.InstructionId,
                            PaymentMethod = "TRF",
                            RequestedExecutionDate = DateTime.UtcNow.AddDays(1),
                            Debtor = new PartyIdentification
                            {
                                Name = request.Debtor.Name,
                                PostalAddress = new PostalAddress
                                {
                                    Country = request.Debtor.Country,
                                    AddressLines = new List<string>()
                                }
                            },
                            DebtorAccount = new CashAccount
                            {
                                Id = new AccountIdentification
                                {
                                    IBAN = request.Debtor.IBAN,
                                    Other = string.IsNullOrWhiteSpace(request.Debtor.IBAN) ? new GenericAccountIdentification
                                    {
                                        Id = request.Debtor.AccountNumber ?? string.Empty
                                    } : null
                                },
                                Currency = request.Currency
                            },
                            DebtorAgent = new FinancialInstitution
                            {
                                FinancialInstitutionId = new FinancialInstitutionIdentification
                                {
                                    BIC = request.Debtor.BIC
                                }
                            },
                            CreditTransferTransactions = new List<CreditTransferTransaction>
                            {
                                CreateCreditTransferTransaction(request)
                            }
                        }
                    }
                }
            };

            return SerializeToXml(document);
        }

        public async Task<string> GeneratePacs008XmlAsync(ISO20022PaymentRequest request)
        {
            await Task.CompletedTask; // Production: async operation completed

            var document = new Pacs008Document
            {
                FIToFICustomerCreditTransfer = new FIToFICustomerCreditTransfer
                {
                    GroupHeader = new GroupHeader
                    {
                        MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        CreationDateTime = DateTime.UtcNow,
                        NumberOfTransactions = "1",
                        ControlSum = request.Amount,
                        InitiatingParty = new PartyIdentification
                        {
                            Name = "KoreNet Payment Gateway",
                            PostalAddress = new PostalAddress
                            {
                                Country = "ZA",
                                AddressLines = new List<string> { "KoreNet Financial Infrastructure" }
                            }
                        }
                    },
                    CreditTransferTransactions = new List<CreditTransferTransaction>
                    {
                        CreateCreditTransferTransaction(request)
                    }
                }
            };

            return SerializeToXml(document);
        }

        private CreditTransferTransaction CreateCreditTransferTransaction(ISO20022PaymentRequest request)
        {
            var transaction = new CreditTransferTransaction
            {
                PaymentIdentification = new PaymentIdentification
                {
                    InstructionId = request.InstructionId,
                    EndToEndId = request.EndToEndId,
                    TransactionId = _koreIdService.GenerateTransactionKoreId(),
                    UETR = request.UETR ?? _validationService.GenerateUETR()
                },
                InterbankSettlementAmount = new ActiveCurrencyAndAmount
                {
                    Currency = request.Currency,
                    Value = request.Amount
                },
                ChargeBearer = "SLEV", // Shared
                CreditorAgent = new FinancialInstitution
                {
                    FinancialInstitutionId = new FinancialInstitutionIdentification
                    {
                        BIC = request.Creditor.BIC,
                        Name = request.Creditor.Name
                    }
                },
                Creditor = new PartyIdentification
                {
                    Name = request.Creditor.Name,
                    PostalAddress = new PostalAddress
                    {
                        Country = request.Creditor.Country,
                        AddressLines = new List<string>()
                    }
                },
                CreditorAccount = new CashAccount
                {
                    Id = new AccountIdentification
                    {
                        IBAN = request.Creditor.IBAN,
                        Other = string.IsNullOrWhiteSpace(request.Creditor.IBAN) ? new GenericAccountIdentification
                        {
                            Id = request.Creditor.AccountNumber ?? string.Empty
                        } : null
                    },
                    Currency = request.Currency
                }
            };

            if (!string.IsNullOrWhiteSpace(request.RemittanceInformation))
            {
                transaction.RemittanceInformation = new RemittanceInformation
                {
                    Unstructured = new List<string> { request.RemittanceInformation }
                };
            }

            return transaction;
        }

        private string SerializeToXml<T>(T obj)
        {
            var serializer = new XmlSerializer(typeof(T));
            using var stringWriter = new StringWriter();
            using var xmlWriter = System.Xml.XmlWriter.Create(stringWriter, new System.Xml.XmlWriterSettings
            {
                Indent = true,
                Encoding = Encoding.UTF8,
                OmitXmlDeclaration = false
            });

            serializer.Serialize(xmlWriter, obj);
            return stringWriter.ToString();
        }

        private async Task<TransmissionResult> TransmitToSwiftNetworkAsync(string xmlMessage, ISO20022PaymentRequest request)
        {
            var swiftEndpoint = Environment.GetEnvironmentVariable("SWIFT_NETWORK_ENDPOINT")
                ?? _configuration.GetValue<string>("SwiftNetwork:Endpoint")
                ?? "https://api.korenet.cloud/api/v1/swift/transmit";

            var client = _httpClientFactory.CreateClient("SwiftNetwork");

            var swiftApiKey = Environment.GetEnvironmentVariable("SWIFT_API_KEY")
                ?? _configuration.GetValue<string>("SwiftNetwork:ApiKey");
            if (!string.IsNullOrEmpty(swiftApiKey))
            {
                client.DefaultRequestHeaders.Authorization =
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", swiftApiKey);
            }

            var payload = new
            {
                messageType = "pacs.008.001.08",
                xmlContent = xmlMessage,
                debtorName = request.Debtor?.Name,
                creditorName = request.Creditor?.Name,
                amount = request.Amount,
                currency = request.Currency,
                uetr = request.UETR,
                transmittedAtUtc = DateTime.UtcNow
            };

            var jsonContent = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json");

            _logger.LogInformation("Transmitting ISO20022 message to SWIFT network at {Endpoint}", swiftEndpoint);

            var response = await client.PostAsync(swiftEndpoint, jsonContent);
            response.EnsureSuccessStatusCode();

            var responseBody = await response.Content.ReadAsStringAsync();
            var result = JsonSerializer.Deserialize<JsonElement>(responseBody);

            return new TransmissionResult
            {
                Success = true,
                Message = result.TryGetProperty("message", out var msg) ? msg.GetString() ?? "Transmission successful" : "Transmission successful"
            };
        }

        private async Task UpdateLedgerAsync(ISO20022PaymentRequest request, ISO20022PaymentResponse response)
        {
            try
            {
                await _auditTrail.LogAsync("LedgerUpdate", new
                {
                    transactionId = response.TransactionId,
                    uetr = response.UETR,
                    amount = request.Amount,
                    currency = request.Currency,
                    debtor = request.Debtor.Name,
                    creditor = request.Creditor.Name,
                    status = response.Status,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Ledger updated for transaction: {TransactionId}", response.TransactionId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating ledger");
            }
        }
    }

    public class TransmissionResult
    {
        public bool Success { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
        public string? ErrorCode { get; set; }
    }
}
