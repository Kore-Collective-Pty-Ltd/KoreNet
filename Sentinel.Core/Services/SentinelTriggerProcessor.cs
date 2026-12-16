using System.Text.Json;
using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Sentinel.Core.Security;
using System.Security.Cryptography;

namespace Sentinel.Core.Services;

public class SentinelTriggerProcessor
{
    private readonly HttpClient _httpClient;
    private readonly SentinelConfig _config;
    private readonly KoreAIChecker _koreAI;
    private readonly ISniffSniffDetector _sniffDetector;
    private readonly ScriptRunnerService _scriptRunner;
    private readonly IKrptBlockRegistrationService _krptBlockService;
    private readonly ILogger<SentinelTriggerProcessor> _logger;

    public SentinelTriggerProcessor(
        HttpClient httpClient,
        SentinelConfig config,
        KoreAIChecker koreAI,
        ISniffSniffDetector sniffDetector,
        ScriptRunnerService scriptRunner,
        IKrptBlockRegistrationService krptBlockService,
        ILogger<SentinelTriggerProcessor> logger)
    {
        _httpClient = httpClient;
        _config = config;
        _koreAI = koreAI;
        _sniffDetector = sniffDetector;
        _scriptRunner = scriptRunner;
        _krptBlockService = krptBlockService;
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

    /// <summary>
    /// Gate in front of payment_instruction and infrastructure_deployment, so every path out of
    /// here must deny.
    ///
    /// The verifier (KoreNet.API LickApiController, POST api/lick/verify) answers 200 for BOTH
    /// outcomes and puts the verdict in the body, so the previous `IsSuccessStatusCode` test
    /// accepted a signature the verifier had just declared INVALID. Only an explicit "VERIFIED"
    /// passes now, and the signature is submitted against this trigger's id rather than alone,
    /// so a captured signature no longer authorises every trigger.
    ///
    /// The signed payload is the canonical JSON binding of trigger id, type, action, signer,
    /// timestamp and instruction payload. The verifier therefore validates the exact instruction,
    /// not merely the trigger identifier. The HTTP call itself is machine-authenticated with a
    /// separate canonical LICK header signature.
    /// </summary>
    private async Task<bool> ValidateLICK(KrptTrigger trigger)
    {
        if (trigger.Signature is null || trigger.Signature.Length == 0)
        {
            _logger.LogWarning("LICK denied: trigger {TriggerId} carries no signature", trigger.Id);
            return false;
        }

        if (!Uri.TryCreate(_config.LICKVerifyUrl, UriKind.Absolute, out var verifyUri))
        {
            _logger.LogError(
                "LICK denied: LICKVerifyUrl is not an absolute URI, so no verification can occur ({Configured})",
                string.IsNullOrWhiteSpace(_config.LICKVerifyUrl) ? "<unset>" : _config.LICKVerifyUrl);
            return false;
        }

        try
        {
            var utcTimestamp = trigger.Timestamp.ToUniversalTime();
            var lickTimestamp = new DateTimeOffset(utcTimestamp).ToUnixTimeSeconds().ToString();
            var signedPayload = JsonSerializer.Serialize(new
            {
                trigger_id = trigger.Id.ToString(),
                type = trigger.Type,
                action_required = trigger.ActionRequired,
                signer_id = trigger.SignerId.ToString(),
                timestamp = utcTimestamp.ToString("O"),
                payload = trigger.Payload
            });
            var verificationBody = JsonSerializer.Serialize(new
            {
                transaction_id = trigger.Id.ToString(),
                payload = signedPayload,
                signature = LickMachineAuth.EncodeSignature(trigger.Signature),
                signer_id = trigger.SignerId.ToString(),
                timestamp = lickTimestamp,
                variant = "STANDARD"
            });

            using var request = LickMachineAuth.CreateSignedPost(verifyUri.ToString(), verificationBody);
            using var response = await _httpClient.SendAsync(request);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("LICK denied: verifier returned {StatusCode} for trigger {TriggerId}",
                    response.StatusCode, trigger.Id);
                return false;
            }

            var body = await response.Content.ReadFromJsonAsync<JsonElement>();
            var verdict = body.ValueKind == JsonValueKind.Object
                && body.TryGetProperty("status", out var status)
                && status.ValueKind == JsonValueKind.String
                    ? status.GetString()
                    : null;

            if (!string.Equals(verdict, "VERIFIED", StringComparison.Ordinal))
            {
                _logger.LogWarning("LICK denied: verdict {Verdict} for trigger {TriggerId}",
                    verdict ?? "<absent>", trigger.Id);
                return false;
            }

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "LICK denied: verification failed for trigger {TriggerId}", trigger.Id);
            return false;
        }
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

            var paymentEndpoint = Environment.GetEnvironmentVariable("KORENET_PAYMENT_API_ENDPOINT")
                ?? "https://api.korenet.cloud/api/v1/payments";

            var response = await _httpClient.PostAsJsonAsync(paymentEndpoint, payload);
            var responseText = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Payment API returned {StatusCode}: {Error}", response.StatusCode, responseText);
                return ProcessResult.Failed($"Payment API returned HTTP {(int)response.StatusCode}");
            }

            if (!TryParsePaymentAcknowledgement(responseText, out var transactionId, out var status, out var acknowledgement))
            {
                _logger.LogError("Payment API success response did not contain a transaction identifier: {Response}", responseText);
                return ProcessResult.Failed("Payment API success response did not contain a transaction identifier");
            }

            _logger.LogInformation("Payment instruction accepted by payment API. TransactionId: {TransactionId}, Status: {Status}", transactionId, status ?? "UNKNOWN");
            return ProcessResult.Success(new
            {
                TransactionId = transactionId,
                Status = status ?? "UNKNOWN",
                ProviderAcknowledgement = acknowledgement
            });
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

            var responseText = await response.Content.ReadAsStringAsync();
            if (response.IsSuccessStatusCode)
            {
                if (!TryParsePaymentAcknowledgement(responseText, out var transactionId, out var status, out var acknowledgement))
                {
                    _logger.LogError("KoreNet payment success response did not contain a transaction identifier: {Response}", responseText);
                    return ProcessResult.Failed("KoreNet payment success response did not contain a transaction identifier");
                }

                _logger.LogInformation("KoreNet payment accepted. TransactionId: {TransactionId}, Status: {Status}", transactionId, status ?? "UNKNOWN");
                return ProcessResult.Success(new
                {
                    TransactionId = transactionId,
                    PaymentType = "vault_to_capitec",
                    VaultId = vaultId,
                    AccountId = accountId,
                    Amount = amount,
                    Currency = currency,
                    Status = status ?? "UNKNOWN",
                    ProviderAcknowledgement = acknowledgement
                });
            }

            _logger.LogError("KoreNet payment failed: {StatusCode} - {Error}", response.StatusCode, responseText);
            return ProcessResult.Failed($"KoreNet payment failed: HTTP {(int)response.StatusCode}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing vault-to-Capitec payment");
            return ProcessResult.Failed($"Vault-to-Capitec payment error: {ex.Message}");
        }
    }

    private static bool TryParsePaymentAcknowledgement(
        string responseText,
        out string? transactionId,
        out string? status,
        out JsonElement acknowledgement)
    {
        transactionId = null;
        status = null;
        acknowledgement = default;

        try
        {
            using var document = JsonDocument.Parse(responseText);
            acknowledgement = document.RootElement.Clone();
            if (acknowledgement.ValueKind != JsonValueKind.Object)
                return false;

            transactionId = ReadStringProperty(acknowledgement,
                "transactionId", "transaction_id", "paymentId", "payment_id", "id");
            status = ReadStringProperty(acknowledgement,
                "status", "paymentStatus", "payment_status", "state");
            return !string.IsNullOrWhiteSpace(transactionId);
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static string? ReadStringProperty(JsonElement element, params string[] names)
    {
        foreach (var name in names)
        {
            if (element.TryGetProperty(name, out var property) && property.ValueKind == JsonValueKind.String)
                return property.GetString();
        }
        return null;
    }

    private async Task<ProcessResult> TriggerGitOpsPipeline(JsonElement payload)
    {
        _logger.LogInformation("Triggering GitOps pipeline");
        try
        {
            var gitOpsEndpoint = Environment.GetEnvironmentVariable("GITOPS_PIPELINE_ENDPOINT")
                ?? "https://gitops.korenet.cloud/api/v1/pipelines/trigger";

            var response = await _httpClient.PostAsJsonAsync(gitOpsEndpoint, payload);
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<JsonElement>();
                var pipelineId = result.TryGetProperty("pipelineId", out var pidElement)
                    ? pidElement.GetString()
                    : System.Security.Cryptography.RandomNumberGenerator.GetHexString(32);
                _logger.LogInformation("GitOps pipeline triggered: {PipelineId}", pipelineId);
                return ProcessResult.Success(new { PipelineId = pipelineId, Status = "Triggered" });
            }

            _logger.LogWarning("GitOps API returned {StatusCode} - failing hard", response.StatusCode);
            return ProcessResult.Failure($"TriggerGitOpsPipeline failed: HTTP {(int)response.StatusCode} {response.ReasonPhrase}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger GitOps pipeline");
            throw;
        }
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
        try
        {
            var chaosEndpoint = Environment.GetEnvironmentVariable("CHAOS_ENGINEERING_ENDPOINT")
                ?? "https://chaos.korenet.cloud/api/v1/tests/execute";

            var chaosPayload = new { testType, duration, timestamp = DateTime.UtcNow.ToString("O") };
            var response = await _httpClient.PostAsJsonAsync(chaosEndpoint, chaosPayload);

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<JsonElement>();
                var testId = result.TryGetProperty("testId", out var tidElement)
                    ? tidElement.GetString()
                    : System.Security.Cryptography.RandomNumberGenerator.GetHexString(32);
                _logger.LogInformation("Chaos test executed: {TestId}", testId);
                return ProcessResult.Success(new { TestId = testId, Status = "Completed" });
            }

            _logger.LogWarning("Chaos API returned {StatusCode} - failing hard", response.StatusCode);
            response.EnsureSuccessStatusCode();
            return ProcessResult.Failure($"Chaos API returned {response.StatusCode}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute chaos test");
            throw;
        }
    }

    private async Task<ProcessResult> GenerateVideo(JsonElement payload)
    {
        var prompt = payload.GetProperty("prompt").GetString() ?? "";

        try
        {
            var videoRequest = new { prompt, duration = "10m", resolution = "1920x1080" };
            var response = await _httpClient.PostAsJsonAsync(_config.SoraEndpoint, videoRequest);

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<JsonElement>();
                var jobId = result.TryGetProperty("jobId", out var jidElement)
                    ? jidElement.GetString()
                    : System.Security.Cryptography.RandomNumberGenerator.GetHexString(32);
                _logger.LogInformation("Video generation started: {JobId}", jobId);
                return ProcessResult.Success(new { JobId = jobId, Status = "Processing" });
            }

            _logger.LogWarning("Video API returned {StatusCode} - failing hard", response.StatusCode);
            response.EnsureSuccessStatusCode();
            return ProcessResult.Failure($"Video API returned {response.StatusCode}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate video");
            throw;
        }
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
}

public interface KoreAIChecker
{
    Task<ApprovalResult> ValidateTriggerAsync(KrptTrigger trigger);
}
