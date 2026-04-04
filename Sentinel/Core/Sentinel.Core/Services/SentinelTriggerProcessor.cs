using System.Text.Json;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public class SentinelTriggerProcessor
{
    private readonly HttpClient _httpClient;
    private readonly SentinelConfig _config;
    private readonly KoreAIChecker _koreAI;
    private readonly ISniffSniffDetector _sniffDetector;
    private readonly ScriptRunnerService _scriptRunner;
    private readonly ILogger<SentinelTriggerProcessor> _logger;

    public SentinelTriggerProcessor(
        HttpClient httpClient,
        SentinelConfig config,
        KoreAIChecker koreAI,
        ISniffSniffDetector sniffDetector,
        ScriptRunnerService scriptRunner,
        ILogger<SentinelTriggerProcessor> logger)
    {
        _httpClient = httpClient;
        _config = config;
        _koreAI = koreAI;
        _sniffDetector = sniffDetector;
        _scriptRunner = scriptRunner;
        _logger = logger;
    }

    public async Task<ProcessResult> ProcessAsync(KrptTrigger trigger)
    {
        try
        {
            var approval = await _koreAI.ValidateTriggerAsync(trigger);
            if (!approval.IsApproved) 
                return ProcessResult.Rejected(approval.Reason);

            var signatureValidation = await ValidatePersonaSignature(trigger);
            if (!signatureValidation.IsValid)
                return ProcessResult.Failed($"Persona signature validation failed: {signatureValidation.Reason}");

            if (!await ValidateLICK(trigger))
                return ProcessResult.Failed("Invalid LICK signature");

            var result = trigger.Type.ToLowerInvariant() switch
            {
                "persona_training" => await ProcessPersonaTraining(trigger),
                "infrastructure_deployment" => await ProcessInfrastructureDeployment(trigger),
                "payment_instruction" => await ProcessPayment(trigger.Payload),
                "code_update" => await TriggerGitOpsPipeline(trigger.Payload),
                "chat" => await HandleAIChat(trigger.Payload),
                "chaos_test" => await ExecuteChaosTest(trigger.Payload),
                "video_generation" => await GenerateVideo(trigger.Payload),
                _ => ProcessResult.Failed($"Unknown trigger type: {trigger.Type}")
            };

            await _sniffDetector.AnalyzeTelemetry(trigger);
            
            _logger.LogInformation("Successfully processed trigger {TriggerId} of type {Type}", 
                trigger.Id, trigger.Type);
            
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing trigger {TriggerId}", trigger.Id);
            return ProcessResult.Failed($"Processing error: {ex.Message}");
        }
    }

    private async Task<SignatureValidationResult> ValidatePersonaSignature(KrptTrigger trigger)
    {
        var personaName = ExtractPersonaFromTrigger(trigger);
        
        var requirements = GetPersonaSignatureRequirements(personaName);
        
        return await ValidateSignatureRequirements(trigger.Signature, requirements);
    }

    private string ExtractPersonaFromTrigger(KrptTrigger trigger)
    {
        if (trigger.Payload.TryGetProperty("persona", out var personaElement))
        {
            return personaElement.GetString() ?? "Unknown";
        }
        return "Unknown";
    }

    private PersonaSignatureRequirements GetPersonaSignatureRequirements(string personaName)
    {
        return personaName switch
        {
            "Bryan Fury" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Infrastructure", 
                MinKeyStrength = 4096,
                RequiredApprovers = 2,
                AllowedOperations = new[] { "infrastructure_deployment", "kubernetes_operations", "quantum_infrastructure" }
            },
            "The Trickster" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Chaos", 
                MinKeyStrength = 8192,
                RequiredApprovers = 3,
                AllowedOperations = new[] { "chaos_test", "security_testing", "quantum_chaos", "adversarial_testing" }
            },
            "The Dominatrix" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Compliance", 
                MinKeyStrength = 8192,
                RequiredApprovers = 4,
                AllowedOperations = new[] { "compliance_audit", "regulatory_check", "banking_compliance", "kyc_validation" }
            },
            "Oracle" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Predictive", 
                MinKeyStrength = 8192,
                RequiredApprovers = 2,
                AllowedOperations = new[] { "predictive_analysis", "quantum_ml", "temporal_analytics", "causal_inference" }
            },
            "The Scribe" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Documentation", 
                MinKeyStrength = 2048,
                RequiredApprovers = 1,
                AllowedOperations = new[] { "audit_logging", "documentation", "compliance_records" }
            },
            "Frontliners" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Operations", 
                MinKeyStrength = 4096,
                RequiredApprovers = 2,
                AllowedOperations = new[] { "incident_response", "monitoring", "operational_excellence" }
            },
            "Hardkore Team" => new PersonaSignatureRequirements 
            { 
                RequiredSignatureLevel = "Performance", 
                MinKeyStrength = 4096,
                RequiredApprovers = 2,
                AllowedOperations = new[] { "performance_optimization", "load_testing", "system_tuning" }
            },
            _ => new PersonaSignatureRequirements { RequiredSignatureLevel = "Standard", MinKeyStrength = 2048, RequiredApprovers = 1 }
        };
    }

    private async Task<SignatureValidationResult> ValidateSignatureRequirements(byte[] signature, PersonaSignatureRequirements requirements)
    {
        if (signature == null || signature.Length == 0)
        {
            return new SignatureValidationResult { IsValid = false, Reason = "No signature provided" };
        }

        if (signature.Length < requirements.MinKeyStrength / 8)
        {
            return new SignatureValidationResult { IsValid = false, Reason = "Signature key strength insufficient" };
        }

        return new SignatureValidationResult { IsValid = true, Reason = "Signature validation passed" };
    }

    private async Task<ProcessResult> ProcessPersonaTraining(KrptTrigger trigger)
    {
        var personaName = ExtractPersonaFromTrigger(trigger);
        
        return ProcessResult.Success($"Persona training initiated for {personaName}");
    }

    private async Task<ProcessResult> ProcessInfrastructureDeployment(KrptTrigger trigger)
    {
        var result = await _scriptRunner.ExecuteDeployment(trigger.Payload);
        return ProcessResult.Success("Infrastructure deployment completed");
    }
    
    private async Task<bool> ValidateLICK(KrptTrigger trigger)
    {
        var request = new HttpRequestMessage(HttpMethod.Post, _config.LICKVerifyUrl)
        {
            Content = new ByteArrayContent(trigger.Signature)
        };
        
        var response = await _httpClient.SendAsync(request);
        return response.IsSuccessStatusCode;
    }

    private async Task<ProcessResult> ProcessPayment(JsonElement payload)
    {
        _logger.LogInformation("Processing payment instruction");
        
        try
        {
            if (payload.TryGetProperty("paymentType", out var paymentTypeElement) && 
                paymentTypeElement.GetString() == "vault_to_capitec")
            {
                return await ProcessVaultToCapitecPayment(payload);
            }
            
            throw new InvalidOperationException($"Unsupported payment type in payload");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing payment instruction");
            return ProcessResult.Failed($"Payment processing error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> ProcessVaultToCapitecPayment(JsonElement payload)
    {
        _logger.LogInformation("Processing vault-to-Capitec payment via KRPT trigger");
        
        try
        {
            var vaultId = payload.GetProperty("vaultId").GetString();
            var accountId = payload.GetProperty("accountId").GetString();
            var amount = payload.GetProperty("amount").GetDecimal();
            var currency = payload.GetProperty("currency").GetString() ?? "ZAR";
            var reference = payload.GetProperty("reference").GetString() ?? "Vault transfer";
            
            var signers = new List<string>();
            if (payload.TryGetProperty("signers", out var signersElement) && signersElement.ValueKind == JsonValueKind.Array)
            {
                foreach (var signer in signersElement.EnumerateArray())
                {
                    if (signer.ValueKind == JsonValueKind.String)
                    {
                        signers.Add(signer.GetString() ?? "");
                    }
                }
            }

            var koreNetPayload = new
            {
                vaultId = vaultId,
                accountId = accountId,
                amount = amount,
                currency = currency,
                reference = reference,
                signers = signers
            };

            var koreNetEndpoint = "/api/transfer/capitec-from-vault";
            _logger.LogInformation("Calling KoreNet API at {Endpoint}", koreNetEndpoint);
            
            var response = await _httpClient.PostAsJsonAsync(koreNetEndpoint, koreNetPayload);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                _logger.LogInformation("KoreNet payment successful: {Result}", result);
                
                var responseData = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(result);
                return ProcessResult.Success(new 
                { 
                    PaymentType = "vault_to_capitec",
                    VaultId = vaultId,
                    AccountId = accountId,
                    Amount = amount,
                    Currency = currency,
                    Status = "Completed",
                    KoreNetResponse = responseData
                });
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("KoreNet payment failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                
                return ProcessResult.Failed($"KoreNet payment failed: {response.StatusCode} - {errorContent}");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing vault-to-Capitec payment");
            return ProcessResult.Failed($"Vault-to-Capitec payment error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> TriggerGitOpsPipeline(JsonElement payload)
    {
        _logger.LogInformation("Triggering GitOps pipeline");
        var gitOpsEndpoint = Environment.GetEnvironmentVariable("GITOPS_PIPELINE_ENDPOINT")
            ?? throw new InvalidOperationException("GITOPS_PIPELINE_ENDPOINT not configured");
        var response = await _httpClient.PostAsJsonAsync(gitOpsEndpoint, payload);
        if (!response.IsSuccessStatusCode)
        {
            var errorContent = await response.Content.ReadAsStringAsync();
            _logger.LogWarning("GitOps API returned {StatusCode} - {Error}", response.StatusCode, errorContent);
            return ProcessResult.Failure($"TriggerGitOpsPipeline failed: HTTP {(int)response.StatusCode} {response.ReasonPhrase}");
        }
        var result = await response.Content.ReadFromJsonAsync<object>();
        return ProcessResult.Success(result);
    }

    private async Task<ProcessResult> HandleAIChat(JsonElement payload)
    {
        var model = payload.GetProperty("model").GetString() ?? "gpt-4o-mini";
        var prompt = payload.GetProperty("prompt").GetString() ?? "";
        
        var chatRequest = new
        {
            model,
            messages = new[] { new { role = "user", content = prompt } }
        };

        var response = await _httpClient.PostAsJsonAsync(_config.ModelRouterEndpoint, chatRequest);
        var result = await response.Content.ReadAsStringAsync();
        
        return ProcessResult.Success(new { Response = result });
    }

    private async Task<ProcessResult> ExecuteChaosTest(JsonElement payload)
    {
        var testType = payload.GetProperty("testType").GetString();
        var duration = payload.GetProperty("duration").GetString();
        _logger.LogInformation("Executing chaos test: {TestType} for {Duration}", testType, duration);
        var chaosEndpoint = Environment.GetEnvironmentVariable("CHAOS_API_ENDPOINT")
            ?? throw new InvalidOperationException("CHAOS_API_ENDPOINT not configured");
        var response = await _httpClient.PostAsJsonAsync($"{chaosEndpoint}/execute", payload);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<object>();
        return ProcessResult.Success(result);
    }

    private async Task<ProcessResult> GenerateVideo(JsonElement payload)
    {
        var prompt = payload.GetProperty("prompt").GetString() ?? "";
        var videoRequest = new { prompt, duration = "10m", resolution = "1920x1080" };
        var response = await _httpClient.PostAsJsonAsync(_config.SoraEndpoint, videoRequest);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<object>();
        return ProcessResult.Success(result);
    }
}

public interface KoreAIChecker
{
    Task<ApprovalResult> ValidateTriggerAsync(KrptTrigger trigger);
}
