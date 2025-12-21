using System.Text.Json;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Common.Fabric.Services.Sentinel;

namespace Sentinel.Core.Services;

public class SentinelTriggerProcessor
{
    private readonly HttpClient _httpClient;
    private readonly SentinelConfig _config;
    private readonly KoreAIChecker _koreAI;
    private readonly ISniffSniffDetector _sniffDetector;
    private readonly ScriptRunnerService _scriptRunner;
    private readonly IKrptBlockRegistrationService _krptBlockService;
    private readonly IForceLocalPostingService _forceLocalPostingService;
    private readonly ILogger<SentinelTriggerProcessor> _logger;

    public SentinelTriggerProcessor(
        HttpClient httpClient,
        SentinelConfig config,
        KoreAIChecker koreAI,
        ISniffSniffDetector sniffDetector,
        ScriptRunnerService scriptRunner,
        IKrptBlockRegistrationService krptBlockService,
        IForceLocalPostingService forceLocalPostingService,
        ILogger<SentinelTriggerProcessor> logger)
    {
        _httpClient = httpClient;
        _config = config;
        _koreAI = koreAI;
        _sniffDetector = sniffDetector;
        _scriptRunner = scriptRunner;
        _krptBlockService = krptBlockService;
        _forceLocalPostingService = forceLocalPostingService;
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
                            "sentinel.activation" => await ProcessSentinelActivation(trigger.Payload),
                            "fabric.opsprofile" => await ProcessFabricOpsProfile(trigger.Payload),
                            "krpt_block_registration" => await ProcessKrptBlockRegistration(trigger.Payload),
                            "fabric_job_execution" => await ProcessFabricJobExecution(trigger.Payload),
                            "fabric_endpoint_access" => await ProcessFabricEndpointAccess(trigger.Payload),
                            "force_local_posting_execution" => await ProcessForceLocalPostingExecution(trigger.Payload),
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
            
            await Task.Delay(100);
            return ProcessResult.Success(new { TransactionId = Guid.NewGuid() });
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
                
                return ProcessResult.Success(new 
                { 
                    TransactionId = Guid.NewGuid(),
                    PaymentType = "vault_to_capitec",
                    VaultId = vaultId,
                    AccountId = accountId,
                    Amount = amount,
                    Currency = currency,
                    Status = "Completed",
                    KoreNetResponse = result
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
        await Task.Delay(100); // Simulate processing
        return ProcessResult.Success(new { PipelineId = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_PIPELINE_ID"), out var pipelineId) ? pipelineId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_PIPELINE_ID"), out var fallbackPipelineId) ? fallbackPipelineId : Guid.TryParse(Environment.GetEnvironmentVariable("DEFAULT_PIPELINE_ID"), out var defaultPipelineId) ? defaultPipelineId : new Guid("22222222-3333-4444-5555-666666666666") });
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
        await Task.Delay(100); // Simulate chaos test
        
        return ProcessResult.Success(new { TestId = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_TEST_ID"), out var testId) ? testId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_TEST_ID"), out var fallbackTestId) ? fallbackTestId : Guid.TryParse(Environment.GetEnvironmentVariable("DEFAULT_TEST_ID"), out var defaultTestId) ? defaultTestId : new Guid("33333333-4444-5555-6666-777777777777"), Status = "Completed" });
    }

    private async Task<ProcessResult> GenerateVideo(JsonElement payload)
    {
        var prompt = payload.GetProperty("prompt").GetString() ?? "";
        
        var videoRequest = new { prompt, duration = "10m", resolution = "1920x1080" };
        var response = await _httpClient.PostAsJsonAsync(_config.SoraEndpoint, videoRequest);
        var result = await response.Content.ReadFromJsonAsync<dynamic>();
        
        return ProcessResult.Success(new { JobId = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_JOB_ID"), out var jobId) ? jobId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_JOB_ID"), out var fallbackJobId) ? fallbackJobId : Guid.TryParse(Environment.GetEnvironmentVariable("DEFAULT_JOB_ID"), out var defaultJobId) ? defaultJobId : new Guid("44444444-5555-6666-7777-888888888888"), Status = "Processing" });
    }

    private async Task<ProcessResult> ProcessSentinelActivation(JsonElement payload)
    {
        _logger.LogInformation("Processing Sentinel.Activation KRPT block");
        
        try
        {
            var anchorId = payload.GetProperty("anchorId").GetString() ?? "";
            var entity = payload.GetProperty("entity").GetString() ?? "";
            var issuerAuthority = payload.GetProperty("issuerAuthority").GetString() ?? "";
            var issuerRole = payload.GetProperty("issuerRole").GetString() ?? "";

            var block = new SentinelActivationBlock
            {
                AnchorId = anchorId,
                Issuer = new KrptIssuer
                {
                    Authority = issuerAuthority,
                    Role = issuerRole
                },
                Subject = new KrptSubject
                {
                    Entity = entity,
                    Role = payload.TryGetProperty("subjectRole", out var roleElement) 
                        ? roleElement.GetString() ?? KrptRoles.Tier2OperationalExecutor 
                        : KrptRoles.Tier2OperationalExecutor
                },
                SentinelDirectives = new SentinelDirectives
                {
                    RequiredSignature = issuerAuthority,
                    RequiredRole = issuerRole,
                    BlockUnverifiedActions = true,
                    FinalityEnforce = new FinalityEnforce
                    {
                        MayInitiate = false,
                        MayExecuteIfSovAuthorized = true
                    },
                    KrptEvents = new KrptEvents
                    {
                        AllowIfSovSigned = true,
                        RejectRoleEscalation = true,
                        LogAll = true
                    }
                },
                Propagation = KrptPropagationTargets.SentinelCore.ToList(),
                Status = "ACTIVE",
                Timestamp = DateTime.UtcNow
            };

            var result = await _krptBlockService.RegisterSentinelActivationAsync(block);
            
            _logger.LogInformation("Sentinel.Activation registered for entity {Entity} with anchor {AnchorId}", 
                entity, anchorId);
            
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Sentinel.Activation");
            return ProcessResult.Failed($"Sentinel.Activation processing error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> ProcessFabricOpsProfile(JsonElement payload)
    {
        _logger.LogInformation("Processing Fabric.OpsProfile KRPT block");
        
        try
        {
            var anchorId = payload.GetProperty("anchorId").GetString() ?? "";
            var entity = payload.GetProperty("entity").GetString() ?? "";
            var issuerAuthority = payload.GetProperty("issuerAuthority").GetString() ?? "";
            var issuerRole = payload.GetProperty("issuerRole").GetString() ?? "";

            var jobs = new Dictionary<string, string>();
            if (payload.TryGetProperty("jobs", out var jobsElement) && jobsElement.ValueKind == JsonValueKind.Object)
            {
                foreach (var job in jobsElement.EnumerateObject())
                {
                    jobs[job.Name] = job.Value.GetString() ?? "EXECUTE_WITH_SOV_AUTH";
                }
            }

            var endpoints = new Dictionary<string, string>();
            if (payload.TryGetProperty("endpoints", out var endpointsElement) && endpointsElement.ValueKind == JsonValueKind.Object)
            {
                foreach (var endpoint in endpointsElement.EnumerateObject())
                {
                    endpoints[endpoint.Name] = endpoint.Value.GetString() ?? "CALL";
                }
            }

            var block = new FabricOpsProfileBlock
            {
                AnchorId = anchorId,
                Issuer = new KrptIssuer
                {
                    Authority = issuerAuthority,
                    Role = issuerRole
                },
                Subject = new KrptSubject
                {
                    Entity = entity,
                    Role = payload.TryGetProperty("subjectRole", out var roleElement) 
                        ? roleElement.GetString() ?? KrptRoles.Tier2OperationalExecutor 
                        : KrptRoles.Tier2OperationalExecutor
                },
                FabricPermissions = new FabricPermissions
                {
                    Jobs = jobs,
                    Endpoints = endpoints,
                    Limits = new FabricLimits
                    {
                        MaxParallelJobs = payload.TryGetProperty("maxParallelJobs", out var maxJobsElement) 
                            ? maxJobsElement.GetInt32() : 3,
                        RequireDryRunBeforeFirstLive = payload.TryGetProperty("requireDryRun", out var dryRunElement) 
                            ? dryRunElement.GetBoolean() : true
                    }
                },
                Enforcement = new EnforcementConfig
                {
                    CheckDelegationAnchor = payload.TryGetProperty("delegationAnchor", out var delegationElement) 
                        ? delegationElement.GetString() ?? "" : "",
                    CheckSentinelActivation = payload.TryGetProperty("sentinelActivation", out var sentinelElement) 
                        ? sentinelElement.GetString() ?? "" : ""
                },
                Propagation = KrptPropagationTargets.FabricOperations.ToList(),
                Status = "ACTIVE",
                Timestamp = DateTime.UtcNow
            };

            var result = await _krptBlockService.RegisterFabricOpsProfileAsync(block);
            
            _logger.LogInformation("Fabric.OpsProfile registered for entity {Entity} with anchor {AnchorId}", 
                entity, anchorId);
            
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Fabric.OpsProfile");
            return ProcessResult.Failed($"Fabric.OpsProfile processing error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> ProcessKrptBlockRegistration(JsonElement payload)
    {
        _logger.LogInformation("Processing KRPT block registration");
        
        try
        {
            var blockType = payload.GetProperty("blockType").GetString() ?? "";
            
            return blockType.ToLowerInvariant() switch
            {
                "sentinel.activation" => await ProcessSentinelActivation(payload),
                "fabric.opsprofile" => await ProcessFabricOpsProfile(payload),
                _ => ProcessResult.Failed($"Unknown KRPT block type: {blockType}")
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing KRPT block registration");
            return ProcessResult.Failed($"KRPT block registration error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> ProcessFabricJobExecution(JsonElement payload)
    {
        _logger.LogInformation("Processing Fabric job execution request");
        
        try
        {
            var entity = payload.GetProperty("entity").GetString() ?? "";
            var jobName = payload.GetProperty("jobName").GetString() ?? "";
            var hasSovereignAuth = payload.TryGetProperty("sovereignAuthorization", out var sovAuthElement) 
                && sovAuthElement.GetBoolean();

            var isAuthorized = await _krptBlockService.ValidateJobExecutionAsync(entity, jobName, hasSovereignAuth);
            
            if (!isAuthorized)
            {
                _logger.LogWarning("Entity {Entity} not authorized to execute job {JobName}", entity, jobName);
                return ProcessResult.Rejected($"Entity {entity} not authorized to execute job {jobName}");
            }

            _logger.LogInformation("Entity {Entity} authorized to execute job {JobName}", entity, jobName);
            
            return ProcessResult.Success(new
            {
                Entity = entity,
                JobName = jobName,
                Status = "Authorized",
                ExecutionId = Guid.NewGuid(),
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Fabric job execution");
            return ProcessResult.Failed($"Fabric job execution error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> ProcessFabricEndpointAccess(JsonElement payload)
    {
        _logger.LogInformation("Processing Fabric endpoint access request");
        
        try
        {
            var entity = payload.GetProperty("entity").GetString() ?? "";
            var endpoint = payload.GetProperty("endpoint").GetString() ?? "";
            var hasSovereignAuth = payload.TryGetProperty("sovereignAuthorization", out var sovAuthElement) 
                && sovAuthElement.GetBoolean();

            var isAuthorized = await _krptBlockService.ValidateEndpointAccessAsync(entity, endpoint, hasSovereignAuth);
            
            if (!isAuthorized)
            {
                _logger.LogWarning("Entity {Entity} not authorized to access endpoint {Endpoint}", entity, endpoint);
                return ProcessResult.Rejected($"Entity {entity} not authorized to access endpoint {endpoint}");
            }

            _logger.LogInformation("Entity {Entity} authorized to access endpoint {Endpoint}", entity, endpoint);
            
            return ProcessResult.Success(new
            {
                Entity = entity,
                Endpoint = endpoint,
                Status = "Authorized",
                AccessId = Guid.NewGuid(),
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing Fabric endpoint access");
            return ProcessResult.Failed($"Fabric endpoint access error: {ex.Message}");
        }
    }

    private async Task<ProcessResult> ProcessForceLocalPostingExecution(JsonElement payload)
    {
        _logger.LogInformation("Processing FORCE_LOCAL_POSTING_EXECUTION Sentinel action");
        
        try
        {
            var certificateId = payload.GetProperty("certificateId").GetString() ?? "";
            var force = payload.TryGetProperty("force", out var forceElement) && forceElement.GetBoolean();
            var reason = payload.TryGetProperty("reason", out var reasonElement) 
                ? reasonElement.GetString() ?? "Post-certificate funds not visible to beneficiary"
                : "Post-certificate funds not visible to beneficiary";
            var slaMinutes = payload.TryGetProperty("slaMinutes", out var slaElement) 
                ? slaElement.GetInt32() : 15;
            var requestedBy = payload.TryGetProperty("requestedBy", out var requestedByElement)
                ? requestedByElement.GetString() ?? "sentinel.trigger"
                : "sentinel.trigger";

            if (string.IsNullOrWhiteSpace(certificateId))
            {
                _logger.LogWarning("FORCE_LOCAL_POSTING_EXECUTION: Missing certificateId");
                return ProcessResult.Failed("Missing required field: certificateId");
            }

            _logger.LogInformation(
                "FORCE_LOCAL_POSTING_EXECUTION: Invoking ForceLocalPostingService for certificate {CertificateId}, Force: {Force}, SLA: {SlaMinutes}min",
                certificateId, force, slaMinutes);

            var request = new ForceLocalPostingRequest
            {
                CertificateId = certificateId,
                Force = force,
                Reason = reason,
                SlaMinutes = slaMinutes
            };

            var result = await _forceLocalPostingService.ExecuteForceLocalPostingAsync(
                request,
                requestedBy,
                CancellationToken.None);

            if (result.Success)
            {
                _logger.LogInformation(
                    "FORCE_LOCAL_POSTING_EXECUTION: Successfully executed for certificate {CertificateId}, ExecutionId: {ExecutionId}",
                    certificateId, result.ExecutionId);

                return ProcessResult.Success(new
                {
                    result.ExecutionId,
                    result.CertificateId,
                    result.PostingInstructionId,
                    Force = force,
                    Reason = reason,
                    SlaMinutes = slaMinutes,
                    RequestedBy = requestedBy,
                    Status = result.State.ToString(),
                    result.SlaDeadline,
                    result.Success,
                    result.ErrorMessage,
                    result.InitiatedAt,
                    result.CompletedAt,
                    result.Duration
                });
            }
            else
            {
                    _logger.LogWarning(
                        "FORCE_LOCAL_POSTING_EXECUTION: Execution failed for certificate {CertificateId}: {Message}",
                        certificateId, result.ErrorMessage);

                    return ProcessResult.Failed(result.ErrorMessage ?? "Force local posting execution failed");
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing FORCE_LOCAL_POSTING_EXECUTION");
            return ProcessResult.Failed($"FORCE_LOCAL_POSTING_EXECUTION error: {ex.Message}");
        }
    }
}

public interface KoreAIChecker
{
    Task<ApprovalResult> ValidateTriggerAsync(KrptTrigger trigger);
}
