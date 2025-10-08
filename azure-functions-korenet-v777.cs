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
            var workflowId = Guid.NewGuid().ToString();
            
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
                return new ReservationResult
                {
                    Success = false,
                    Error = ex.Message
                };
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
                return new TransactionResult
                {
                    Success = false,
                    Error = ex.Message
                };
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
                    Id = Guid.NewGuid().ToString(),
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
                    AKSServices = await CheckAKSServicesHealth()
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
}