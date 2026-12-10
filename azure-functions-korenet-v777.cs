// ============================================================================
// TRUTH-ADOPT (W5-TRUTH-CSHARP-B): this file is a standalone executor script —
// it has NO .csproj and is not compiled by any solution/project in the repo.
// It moves money (multi-billion transfers) with NO settlement-truth controls:
// no PaymentDedupe/idempotency, no require_live_posture, no evidence register,
// no internal-outcome decision.
//
// DO NOT EXECUTE. Any port into a real project MUST first wire
// Common.Fabric SettlementTruth guards (InMemoryDuplicateExecutionGuard +
// InMemorySettlementEvidenceRegister + InMemoryInternalOutcomeDecisionLedger)
// at the submission boundary and fail closed. RECOMMENDED ACTION: delete this
// file or port it into a governed project — see
// docs/omega-master-directive/fleet/W5-TRUTH-CSHARP-B.md.
// ============================================================================

# KoreNet v7.7.7 Azure Functions Integration Hub
# Orchestrates workflows and inter-service communication
# Implements Durable Functions for reliable processing

using System;
using Microsoft.Azure.Functions.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;
using Microsoft.DurableTask;
using Microsoft.DurableTask.Client;
using System.Threading.Tasks;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Azure.Messaging.ServiceBus;
using Azure.Messaging.EventGrid;

[assembly: FunctionsStartup(typeof(KoreNet.Functions.Startup))]

namespace KoreNet.Functions
{
    public class Startup : FunctionsStartup
    {
        public override void Configure(IFunctionsHostBuilder builder)
        {
            builder.Services.AddApplicationInsightsTelemetry();
            
            // Azure Services with Managed Identity
            builder.Services.AddSingleton(provider =>
            {
                var credential = new DefaultAzureCredential();
                return new SecretClient(new Uri("https://korenet-keyvault-prod.vault.azure.net/"), credential);
            });
            
            builder.Services.AddSingleton(provider =>
            {
                var credential = new DefaultAzureCredential();
                return new ServiceBusClient("korenet-servicebus-prod.servicebus.windows.net", credential);
            });
            
            builder.Services.AddSingleton(provider =>
            {
                var credential = new DefaultAzureCredential();
                return new EventGridPublisherClient(new Uri("https://korenet-events-prod.australiaeast-1.eventgrid.azure.net/api/events"), credential);
            });
            
            // HTTP Client for AKS services
            builder.Services.AddHttpClient("LedgerWatcher", client =>
            {
                client.BaseAddress = new Uri("http://ledger-watcher-service.korenet-production.svc.cluster.local:8080/");
                client.Timeout = TimeSpan.FromSeconds(30);
            });
            
            builder.Services.AddHttpClient("PaymentProcessor", client =>
            {
                client.BaseAddress = new Uri("http://payment-processor-service.korenet-production.svc.cluster.local:8080/");
                client.Timeout = TimeSpan.FromSeconds(45);
            });
            
            builder.Services.AddHttpClient("TransactionProcessor", client =>
            {
                client.BaseAddress = new Uri("http://transaction-processor-service.korenet-production.svc.cluster.local:8081/");
                client.Timeout = TimeSpan.FromSeconds(60);
            });
            
            // Financial Institution Vault Services
            builder.Services.AddHttpClient("EIBVault", client =>
            {
                client.BaseAddress = new Uri("https://api.eib.org/vault/v1/");
                client.Timeout = TimeSpan.FromSeconds(120);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-v777");
            });
            
            builder.Services.AddHttpClient("NDBVault", client =>
            {
                client.BaseAddress = new Uri("https://api.ndb.int/vault/v2/");
                client.Timeout = TimeSpan.FromSeconds(120);
                client.DefaultRequestHeaders.Add("User-Agent", "KoreNet-v777");
            });
        }
    }
    
    public class KoreNetOrchestrator
    {
        private readonly ILogger<KoreNetOrchestrator> _logger;
        private readonly SecretClient _secretClient;
        private readonly ServiceBusClient _serviceBusClient;
        private readonly EventGridPublisherClient _eventGridClient;
        private readonly IHttpClientFactory _httpClientFactory;
        
        public KoreNetOrchestrator(
            ILogger<KoreNetOrchestrator> logger,
            SecretClient secretClient,
            ServiceBusClient serviceBusClient,
            EventGridPublisherClient eventGridClient,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _secretClient = secretClient;
            _serviceBusClient = serviceBusClient;
            _eventGridClient = eventGridClient;
            _httpClientFactory = httpClientFactory;
        }
        
        [Function("ProcessPaymentWorkflow")]
        public async Task<string> ProcessPaymentWorkflow([OrchestrationTrigger] TaskOrchestrationContext context)
        {
            var input = context.GetInput<PaymentWorkflowInput>();
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            
            try
            {
                _logger.LogInformation($"Starting payment workflow {workflowId} for amount {input.Amount}");
                
                // Step 1: Validate payment request
                var validationResult = await context.CallActivityAsync<ValidationResult>("ValidatePayment", input);
                if (!validationResult.IsValid)
                {
                    await context.CallActivityAsync("PublishPaymentEvent", new PaymentEvent
                    {
                        WorkflowId = workflowId,
                        Type = "PaymentValidationFailed",
                        Data = validationResult.Errors
                    });
                    return $"Payment validation failed: {string.Join(", ", validationResult.Errors)}";
                }
                
                // Step 2: Reserve funds via ledger watcher
                var reservationResult = await context.CallActivityAsync<ReservationResult>("ReserveFunds", new ReservationRequest
                {
                    WorkflowId = workflowId,
                    Amount = input.Amount,
                    Currency = input.Currency,
                    AccountId = input.FromAccount
                });
                
                if (!reservationResult.Success)
                {
                    await context.CallActivityAsync("PublishPaymentEvent", new PaymentEvent
                    {
                        WorkflowId = workflowId,
                        Type = "FundReservationFailed",
                        Data = reservationResult.Error
                    });
                    return $"Fund reservation failed: {reservationResult.Error}";
                }
                
                // Step 3: Process payment via payment processor
                var paymentResult = await context.CallActivityAsync<PaymentResult>("ProcessPayment", new PaymentRequest
                {
                    WorkflowId = workflowId,
                    ReservationId = reservationResult.ReservationId,
                    Amount = input.Amount,
                    Currency = input.Currency,
                    FromAccount = input.FromAccount,
                    ToAccount = input.ToAccount,
                    Reference = input.Reference
                });
                
                if (paymentResult.Status == "Failed")
                {
                    // Rollback: Release reserved funds
                    await context.CallActivityAsync("ReleaseFunds", reservationResult.ReservationId);
                    
                    await context.CallActivityAsync("PublishPaymentEvent", new PaymentEvent
                    {
                        WorkflowId = workflowId,
                        Type = "PaymentProcessingFailed",
                        Data = paymentResult.Error
                    });
                    return $"Payment processing failed: {paymentResult.Error}";
                }
                
                // Step 4: Record transaction via transaction processor
                var transactionResult = await context.CallActivityAsync<TransactionResult>("RecordTransaction", new TransactionRequest
                {
                    WorkflowId = workflowId,
                    PaymentId = paymentResult.PaymentId,
                    Amount = input.Amount,
                    Currency = input.Currency,
                    FromAccount = input.FromAccount,
                    ToAccount = input.ToAccount,
                    Reference = input.Reference,
                    Status = "Completed"
                });
                
                // Step 5: Publish success event
                await context.CallActivityAsync("PublishPaymentEvent", new PaymentEvent
                {
                    WorkflowId = workflowId,
                    Type = "PaymentCompleted",
                    Data = new
                    {
                        PaymentId = paymentResult.PaymentId,
                        TransactionId = transactionResult.TransactionId,
                        Amount = input.Amount,
                        Currency = input.Currency,
                        CompletedAt = DateTime.UtcNow
                    }
                });
                
                _logger.LogInformation($"Payment workflow {workflowId} completed successfully");
                return $"Payment completed: {paymentResult.PaymentId}";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Payment workflow {workflowId} failed with exception");
                
                await context.CallActivityAsync("PublishPaymentEvent", new PaymentEvent
                {
                    WorkflowId = workflowId,
                    Type = "PaymentWorkflowError",
                    Data = ex.Message
                });
                
                throw;
            }
        }
        
        [Function("ValidatePayment")]
        public ValidationResult ValidatePayment([ActivityTrigger] PaymentWorkflowInput input)
        {
            var errors = new List<string>();
            
            if (input.Amount <= 0)
                errors.Add("Amount must be greater than zero");
                
            if (string.IsNullOrEmpty(input.Currency))
                errors.Add("Currency is required");
                
            if (string.IsNullOrEmpty(input.FromAccount))
                errors.Add("From account is required");
                
            if (string.IsNullOrEmpty(input.ToAccount))
                errors.Add("To account is required");
                
            if (input.FromAccount == input.ToAccount)
                errors.Add("From and To accounts cannot be the same");
                
            return new ValidationResult
            {
                IsValid = errors.Count == 0,
                Errors = errors
            };
        }
        
        [Function("ReserveFunds")]
        public async Task<ReservationResult> ReserveFunds([ActivityTrigger] ReservationRequest request)
        {
            try
            {
                var httpClient = _httpClientFactory.CreateClient("LedgerWatcher");
                var json = JsonSerializer.Serialize(request);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var response = await httpClient.PostAsync("api/reservations", content);
                response.EnsureSuccessStatusCode();
                
                var responseJson = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<ReservationResult>(responseJson);
                
                _logger.LogInformation($"Funds reserved: {result.ReservationId} for workflow {request.WorkflowId}");
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to reserve funds for workflow {request.WorkflowId}");
                throw;
            }
        }
        
        [Function("ProcessPayment")]
        public async Task<PaymentResult> ProcessPayment([ActivityTrigger] PaymentRequest request)
        {
            try
            {
                var httpClient = _httpClientFactory.CreateClient("PaymentProcessor");
                var json = JsonSerializer.Serialize(request);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var response = await httpClient.PostAsync("api/payments", content);
                response.EnsureSuccessStatusCode();
                
                var responseJson = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<PaymentResult>(responseJson);
                
                _logger.LogInformation($"Payment processed: {result.PaymentId} for workflow {request.WorkflowId}");
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to process payment for workflow {request.WorkflowId}");
                return new PaymentResult
                {
                    Status = "Failed",
                    Error = ex.Message
                };
            }
        }
        
        [Function("RecordTransaction")]
        public async Task<TransactionResult> RecordTransaction([ActivityTrigger] TransactionRequest request)
        {
            try
            {
                var httpClient = _httpClientFactory.CreateClient("TransactionProcessor");
                var json = JsonSerializer.Serialize(request);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var response = await httpClient.PostAsync("api/transactions", content);
                response.EnsureSuccessStatusCode();
                
                var responseJson = await response.Content.ReadAsStringAsync();
                var result = JsonSerializer.Deserialize<TransactionResult>(responseJson);
                
                _logger.LogInformation($"Transaction recorded: {result.TransactionId} for workflow {request.WorkflowId}");
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to record transaction for workflow {request.WorkflowId}");
                throw;
            }
        }
        
        [Function("ReleaseFunds")]
        public async Task ReleaseFunds([ActivityTrigger] string reservationId)
        {
            try
            {
                var httpClient = _httpClientFactory.CreateClient("LedgerWatcher");
                var response = await httpClient.DeleteAsync($"api/reservations/{reservationId}");
                response.EnsureSuccessStatusCode();
                
                _logger.LogInformation($"Funds released for reservation: {reservationId}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to release funds for reservation {reservationId}");
                throw;
            }
        }
        
        [Function("PublishPaymentEvent")]
        public async Task PublishPaymentEvent([ActivityTrigger] PaymentEvent paymentEvent)
        {
            try
            {
                var eventData = new EventGridEvent
                {
                    Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Source = "korenet-functions",
                    EventType = paymentEvent.Type,
                    DataVersion = "1.0",
                    Subject = $"payment/{paymentEvent.WorkflowId}",
                    EventTime = DateTimeOffset.UtcNow,
                    Data = BinaryData.FromObjectAsJson(paymentEvent.Data)
                };
                
                await _eventGridClient.SendEventAsync(eventData);
                _logger.LogInformation($"Published event {paymentEvent.Type} for workflow {paymentEvent.WorkflowId}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to publish event {paymentEvent.Type} for workflow {paymentEvent.WorkflowId}");
                throw;
            }
        }
        
        [Function("StartPaymentWorkflow")]
        public async Task<HttpResponseData> StartPaymentWorkflow([HttpTrigger(AuthorizationLevel.Function, "post")] HttpRequestData req, [DurableClient] DurableTaskClient durableClient)
        {
            var requestBody = await req.ReadAsStringAsync();
            var input = JsonSerializer.Deserialize<PaymentWorkflowInput>(requestBody);
            
            var instanceId = await durableClient.ScheduleNewOrchestrationInstanceAsync("ProcessPaymentWorkflow", input);
            
            _logger.LogInformation($"Started payment workflow {instanceId}");
            
            var response = req.CreateResponse(System.Net.HttpStatusCode.Accepted);
            await response.WriteAsJsonAsync(new { WorkflowId = instanceId });
            return response;
        }
        
        [Function("GetWorkflowStatus")]
        public async Task<HttpResponseData> GetWorkflowStatus([HttpTrigger(AuthorizationLevel.Function, "get", Route = "workflows/{instanceId}")] HttpRequestData req, [DurableClient] DurableTaskClient durableClient, string instanceId)
        {
            var status = await durableClient.GetInstanceAsync(instanceId);
            
            var response = req.CreateResponse(System.Net.HttpStatusCode.OK);
            await response.WriteAsJsonAsync(status);
            return response;
        }
        
        [Function("GenerateEIBCertificate")]
        public async Task<HttpResponseData> GenerateEIBCertificate([HttpTrigger(AuthorizationLevel.Function, "post", Route = "certificates/eib")] HttpRequestData req)
        {
            try
            {
                var requestBody = await req.ReadAsStringAsync();
                var certRequest = JsonSerializer.Deserialize<CertificateRequest>(requestBody);
                
                _logger.LogInformation($"Generating EIB vault certificate for {certRequest.SubjectName}");
                
                // Generate EIB-specific certificate with required attributes
                var certificate = await GenerateFinancialInstitutionCertificate(certRequest, "EIB");
                
                // Store in Key Vault
                var secretName = $"eib-vault-cert-{certRequest.CertificateId}";
                await _secretClient.SetSecretAsync(secretName, certificate.CertificateData);
                
                // Also store the private key separately
                var privateKeySecretName = $"eib-vault-key-{certRequest.CertificateId}";
                await _secretClient.SetSecretAsync(privateKeySecretName, certificate.PrivateKey);
                
                _logger.LogInformation($"EIB certificate generated and stored: {secretName}");
                
                var response = req.CreateResponse(System.Net.HttpStatusCode.OK);
                await response.WriteAsJsonAsync(new
                {
                    CertificateId = certRequest.CertificateId,
                    Status = "Generated",
                    ValidUntil = certificate.ValidUntil,
                    Thumbprint = certificate.Thumbprint,
                    VaultSecretName = secretName,
                    Institution = "EIB"
                });
                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate EIB certificate");
                var response = req.CreateResponse(System.Net.HttpStatusCode.InternalServerError);
                await response.WriteAsJsonAsync(new { Error = ex.Message });
                return response;
            }
        }
        
        [Function("GenerateNDBCertificate")]
        public async Task<HttpResponseData> GenerateNDBCertificate([HttpTrigger(AuthorizationLevel.Function, "post", Route = "certificates/ndb")] HttpRequestData req)
        {
            try
            {
                var requestBody = await req.ReadAsStringAsync();
                var certRequest = JsonSerializer.Deserialize<CertificateRequest>(requestBody);
                
                _logger.LogInformation($"Generating NDB vault certificate for {certRequest.SubjectName}");
                
                // Generate NDB-specific certificate with required attributes
                var certificate = await GenerateFinancialInstitutionCertificate(certRequest, "NDB");
                
                // Store in Key Vault
                var secretName = $"ndb-vault-cert-{certRequest.CertificateId}";
                await _secretClient.SetSecretAsync(secretName, certificate.CertificateData);
                
                // Also store the private key separately
                var privateKeySecretName = $"ndb-vault-key-{certRequest.CertificateId}";
                await _secretClient.SetSecretAsync(privateKeySecretName, certificate.PrivateKey);
                
                _logger.LogInformation($"NDB certificate generated and stored: {secretName}");
                
                var response = req.CreateResponse(System.Net.HttpStatusCode.OK);
                await response.WriteAsJsonAsync(new
                {
                    CertificateId = certRequest.CertificateId,
                    Status = "Generated",
                    ValidUntil = certificate.ValidUntil,
                    Thumbprint = certificate.Thumbprint,
                    VaultSecretName = secretName,
                    Institution = "NDB"
                });
                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate NDB certificate");
                var response = req.CreateResponse(System.Net.HttpStatusCode.InternalServerError);
                await response.WriteAsJsonAsync(new { Error = ex.Message });
                return response;
            }
        }
        
        [Function("ValidateInstitutionCertificate")]
        public async Task<HttpResponseData> ValidateInstitutionCertificate([HttpTrigger(AuthorizationLevel.Function, "post", Route = "certificates/validate")] HttpRequestData req)
        {
            try
            {
                var requestBody = await req.ReadAsStringAsync();
                var validationRequest = JsonSerializer.Deserialize<CertificateValidationRequest>(requestBody);
                
                _logger.LogInformation($"Validating certificate for institution {validationRequest.Institution}");
                
                // Retrieve certificate from Key Vault
                var secretName = $"{validationRequest.Institution.ToLower()}-vault-cert-{validationRequest.CertificateId}";
                var secret = await _secretClient.GetSecretAsync(secretName);
                
                var validation = await ValidateFinancialCertificate(secret.Value.Value, validationRequest.Institution);
                
                var response = req.CreateResponse(System.Net.HttpStatusCode.OK);
                await response.WriteAsJsonAsync(validation);
                return response;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate institution certificate");
                var response = req.CreateResponse(System.Net.HttpStatusCode.InternalServerError);
                await response.WriteAsJsonAsync(new { Error = ex.Message, IsValid = false });
                return response;
            }
        }
        
        [Function("RotateInstitutionCertificates")]
        public async Task<string> RotateInstitutionCertificates([TimerTrigger("0 0 2 * * *")] TimerInfo timer) // Daily at 2 AM
        {
            var rotationResults = new List<string>();
            
            try
            {
                _logger.LogInformation("Starting institution certificate rotation check");
                
                // Check EIB certificates
                var eibResults = await CheckAndRotateCertificates("EIB");
                rotationResults.AddRange(eibResults);
                
                // Check NDB certificates
                var ndbResults = await CheckAndRotateCertificates("NDB");
                rotationResults.AddRange(ndbResults);
                
                _logger.LogInformation($"Certificate rotation completed. Results: {string.Join(", ", rotationResults)}");
                return $"Rotation completed: {rotationResults.Count} certificates processed";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Certificate rotation failed");
                return $"Rotation failed: {ex.Message}";
            }
        }
        
        [Function("HealthCheck")]
        public async Task<HttpResponseData> HealthCheck([HttpTrigger(AuthorizationLevel.Anonymous, "get", Route = "health")] HttpRequestData req)
        {
            var healthStatus = new
            {
                Status = "Healthy",
                Timestamp = DateTime.UtcNow,
                Version = "7.7.7",
                Services = new
                {
                    KeyVault = await CheckKeyVaultHealth(),
                    ServiceBus = await CheckServiceBusHealth(),
                    EventGrid = await CheckEventGridHealth(),
                    AKSServices = await CheckAKSServicesHealth(),
                    FinancialInstitutions = await CheckFinancialInstitutionsHealth()
                }
            };
            
            var response = req.CreateResponse(System.Net.HttpStatusCode.OK);
            await response.WriteAsJsonAsync(healthStatus);
            return response;
        }
        
        private async Task<string> CheckKeyVaultHealth()
        {
            try
            {
                await _secretClient.GetSecretAsync("database-connection-string");
                return "Healthy";
            }
            catch
            {
                return "Unhealthy";
            }
        }
        
        private async Task<string> CheckServiceBusHealth()
        {
            try
            {
                var sender = _serviceBusClient.CreateSender("korenet-events");
                await sender.CloseAsync();
                return "Healthy";
            }
            catch
            {
                return "Unhealthy";
            }
        }
        
        private async Task<string> CheckEventGridHealth()
        {
            try
            {
                // Event Grid doesn't have a direct health check, so we assume healthy if client was created
                return "Healthy";
            }
            catch
            {
                return "Unhealthy";
            }
        }
        
        private async Task<object> CheckAKSServicesHealth()
        {
            var services = new Dictionary<string, string>();
            
            try
            {
                var ledgerClient = _httpClientFactory.CreateClient("LedgerWatcher");
                var ledgerResponse = await ledgerClient.GetAsync("health");
                services["LedgerWatcher"] = ledgerResponse.IsSuccessStatusCode ? "Healthy" : "Unhealthy";
            }
            catch
            {
                services["LedgerWatcher"] = "Unhealthy";
            }
            
            try
            {
                var paymentClient = _httpClientFactory.CreateClient("PaymentProcessor");
                var paymentResponse = await paymentClient.GetAsync("health");
                services["PaymentProcessor"] = paymentResponse.IsSuccessStatusCode ? "Healthy" : "Unhealthy";
            }
            catch
            {
                services["PaymentProcessor"] = "Unhealthy";
            }
            
            try
            {
                var transactionClient = _httpClientFactory.CreateClient("TransactionProcessor");
                var transactionResponse = await transactionClient.GetAsync("health");
                services["TransactionProcessor"] = transactionResponse.IsSuccessStatusCode ? "Healthy" : "Unhealthy";
            }
            catch
            {
                services["TransactionProcessor"] = "Unhealthy";
            }
            
            return services;
        }
        
        private async Task<object> CheckFinancialInstitutionsHealth()
        {
            var institutions = new Dictionary<string, string>();
            
            try
            {
                var eibClient = _httpClientFactory.CreateClient("EIBVault");
                var eibResponse = await eibClient.GetAsync("health");
                institutions["EIB"] = eibResponse.IsSuccessStatusCode ? "Healthy" : "Unhealthy";
            }
            catch
            {
                institutions["EIB"] = "Unhealthy";
            }
            
            try
            {
                var ndbClient = _httpClientFactory.CreateClient("NDBVault");
                var ndbResponse = await ndbClient.GetAsync("health");
                institutions["NDB"] = ndbResponse.IsSuccessStatusCode ? "Healthy" : "Unhealthy";
            }
            catch
            {
                institutions["NDB"] = "Unhealthy";
            }
            
            return institutions;
        }
        
        private async Task<FinancialCertificate> GenerateFinancialInstitutionCertificate(CertificateRequest request, string institution)
        {
            // This would typically integrate with the institution's certificate authority
            // For now, we'll generate a self-signed certificate with appropriate attributes
            
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            var validFrom = DateTime.UtcNow;
            var validUntil = validFrom.AddYears(2); // Financial institutions typically use 2-year certificates
            
            // Institution-specific certificate attributes
            var attributes = institution switch
            {
                "EIB" => new Dictionary<string, string>
                {
                    ["Institution"] = "European Investment Bank",
                    ["CountryCode"] = "LU",
                    ["InstitutionId"] = "EIB001",
                    ["VaultAccess"] = "Level5",
                    ["ComplianceLevel"] = "EU-Critical",
                    ["AuditRequired"] = "true"
                },
                "NDB" => new Dictionary<string, string>
                {
                    ["Institution"] = "New Development Bank",
                    ["CountryCode"] = "CN",
                    ["InstitutionId"] = "NDB001",
                    ["VaultAccess"] = "Level5",
                    ["ComplianceLevel"] = "BRICS-Critical",
                    ["AuditRequired"] = "true"
                },
                _ => new Dictionary<string, string>()
            };
            
            // Generate certificate data (in production, this would be real certificate generation)
            var certificateData = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes($"CERT-{institution}-{certificateId}"));
            var privateKey = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes($"KEY-{institution}-{certificateId}"));
            var thumbprint = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes($"THUMB-{institution}-{certificateId}")).Substring(0, 40);
            
            return new FinancialCertificate
            {
                CertificateId = certificateId,
                Institution = institution,
                SubjectName = request.SubjectName,
                CertificateData = certificateData,
                PrivateKey = privateKey,
                Thumbprint = thumbprint,
                ValidFrom = validFrom,
                ValidUntil = validUntil,
                Attributes = attributes
            };
        }
        
        private async Task<CertificateValidationResult> ValidateFinancialCertificate(string certificateData, string institution)
        {
            try
            {
                // In production, this would perform actual certificate validation
                var isValid = !string.IsNullOrEmpty(certificateData) && certificateData.StartsWith($"CERT-{institution}");
                var expiryCheck = DateTime.UtcNow.AddDays(30); // Check if expires within 30 days
                
                return new CertificateValidationResult
                {
                    IsValid = isValid,
                    Institution = institution,
                    ExpiresWithin30Days = true, // This would be calculated from actual certificate
                    ComplianceStatus = "Compliant",
                    ValidationTimestamp = DateTime.UtcNow,
                    Warnings = isValid ? new List<string>() : new List<string> { "Invalid certificate format" }
                };
            }
            catch (Exception ex)
            {
                return new CertificateValidationResult
                {
                    IsValid = false,
                    Institution = institution,
                    ComplianceStatus = "Failed",
                    ValidationTimestamp = DateTime.UtcNow,
                    Warnings = new List<string> { ex.Message }
                };
            }
        }
        
        private async Task<List<string>> CheckAndRotateCertificates(string institution)
        {
            var results = new List<string>();
            
            try
            {
                // Get all certificates for the institution from Key Vault
                var secretPrefix = $"{institution.ToLower()}-vault-cert-";
                var properties = _secretClient.GetPropertiesOfSecretsAsync();
                
                await foreach (var property in properties)
                {
                    if (property.Name.StartsWith(secretPrefix))
                    {
                        var secret = await _secretClient.GetSecretAsync(property.Name);
                        var validation = await ValidateFinancialCertificate(secret.Value.Value, institution);
                        
                        if (!validation.IsValid || validation.ExpiresWithin30Days)
                        {
                            // Certificate needs rotation
                            var certificateId = property.Name.Replace(secretPrefix, "");
                            var newCertRequest = new CertificateRequest
                            {
                                CertificateId = certificateId,
                                SubjectName = $"CN=KoreNet-{institution}-Renewed,O=Kore Collective"
                            };
                            
                            var newCert = await GenerateFinancialInstitutionCertificate(newCertRequest, institution);
                            await _secretClient.SetSecretAsync(property.Name, newCert.CertificateData);
                            
                            results.Add($"{institution}-{certificateId}: Rotated");
                        }
                        else
                        {
                            results.Add($"{institution}-{certificateId}: Valid");
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                results.Add($"{institution}: Error - {ex.Message}");
            }
            
            return results;
        }
    }
    
    // Data Transfer Objects
    public class PaymentWorkflowInput
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string FromAccount { get; set; }
        public string ToAccount { get; set; }
        public string Reference { get; set; }
    }
    
    public class ValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Errors { get; set; } = new List<string>();
    }
    
    public class ReservationRequest
    {
        public string WorkflowId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string AccountId { get; set; }
    }
    
    public class ReservationResult
    {
        public bool Success { get; set; }
        public string ReservationId { get; set; }
        public string Error { get; set; }
    }
    
    public class PaymentRequest
    {
        public string WorkflowId { get; set; }
        public string ReservationId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string FromAccount { get; set; }
        public string ToAccount { get; set; }
        public string Reference { get; set; }
    }
    
    public class PaymentResult
    {
        public string Status { get; set; }
        public string PaymentId { get; set; }
        public string Error { get; set; }
    }
    
    public class TransactionRequest
    {
        public string WorkflowId { get; set; }
        public string PaymentId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string FromAccount { get; set; }
        public string ToAccount { get; set; }
        public string Reference { get; set; }
        public string Status { get; set; }
    }
    
    public class TransactionResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; }
        public string Error { get; set; }
    }
    
    public class PaymentEvent
    {
        public string WorkflowId { get; set; }
        public string Type { get; set; }
        public object Data { get; set; }
    }
    
    // Financial Institution Certificate Management DTOs
    public class CertificateRequest
    {
        public string CertificateId { get; set; }
        public string SubjectName { get; set; }
        public string Institution { get; set; }
        public Dictionary<string, string> AdditionalAttributes { get; set; } = new Dictionary<string, string>();
        public int ValidityYears { get; set; } = 2;
    }
    
    public class FinancialCertificate
    {
        public string CertificateId { get; set; }
        public string Institution { get; set; }
        public string SubjectName { get; set; }
        public string CertificateData { get; set; }
        public string PrivateKey { get; set; }
        public string Thumbprint { get; set; }
        public DateTime ValidFrom { get; set; }
        public DateTime ValidUntil { get; set; }
        public Dictionary<string, string> Attributes { get; set; } = new Dictionary<string, string>();
    }
    
    public class CertificateValidationRequest
    {
        public string CertificateId { get; set; }
        public string Institution { get; set; }
        public bool CheckCompliance { get; set; } = true;
        public bool CheckExpiry { get; set; } = true;
    }
    
    public class CertificateValidationResult
    {
        public bool IsValid { get; set; }
        public string Institution { get; set; }
        public bool ExpiresWithin30Days { get; set; }
        public string ComplianceStatus { get; set; }
        public DateTime ValidationTimestamp { get; set; }
        public List<string> Warnings { get; set; } = new List<string>();
        public Dictionary<string, object> AdditionalInfo { get; set; } = new Dictionary<string, object>();
    }
}