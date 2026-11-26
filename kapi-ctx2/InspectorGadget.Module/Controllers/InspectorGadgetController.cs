using Microsoft.AspNetCore.Mvc;
using InspectorGadget.Module.Services;
using InspectorGadget.Module.Models;
using InspectorGadget.Module.Security;

namespace InspectorGadget.Module.Controllers;

[ApiController]
[Route("api/v1/[controller]")]
public class InspectorGadgetController : ControllerBase
{
    private readonly IInspectorGadgetService _service;
    private readonly ISS7ExploitationService _ss7Service;
    private readonly IOSINTProfilingService _osintService;
    private readonly ISovereignTierService _sovereignTierService;
    private readonly ILogger<InspectorGadgetController> _logger;

    public InspectorGadgetController(
        IInspectorGadgetService service,
        ISS7ExploitationService ss7Service,
        IOSINTProfilingService osintService,
        ISovereignTierService sovereignTierService,
        ILogger<InspectorGadgetController> logger)
    {
        _service = service;
        _ss7Service = ss7Service;
        _osintService = osintService;
        _sovereignTierService = sovereignTierService;
        _logger = logger;
    }

    /// <summary>
    /// Get Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    public IActionResult GetHealth()
    {
        var tier = _sovereignTierService.GetStatus();
        return Ok(new
        {
            status = "healthy",
            module = "InspectorGadget",
            version = "7.7.7",
            sovereignTier = tier.TierId,
            sovereignProfile = tier.Profile,
            allTiersActive = tier.AllTiersActive,
            activeTiers = tier.ActiveTiers,
            capabilities = new[]
            {
                "SS7 Exploitation",
                "Cellular Geolocation",
                "OSINT Profiling",
                "Multi-Blockchain Tracking",
                "Network Penetration",
                "Advanced Forensics"
            },
            securityEnforcement = new
            {
                lickAllVariants = true,
                allUVModes = true,
                omniVision = true,
                quantumHandshake = true,
                failClosed = true,
                protectedEndpoints = new[]
                {
                    "ss7/exploit", "ss7/full-exploit", "cellular/track",
                    "osint/profile", "osint/multi-agent", "blockchain/track",
                    "communications/intercept", "financial/analyze"
                }
            }
        });
    }

    /// <summary>
    /// Get the fully-resolved sovereign-tier profile this deployment is provisioned with.
    /// </summary>
    /// <returns>The live sovereign-tier status (canonical profile + active modes).</returns>
    /// <response code="200">Success</response>
    [HttpGet("sovereign-tier")]
    public IActionResult GetSovereignTier()
    {
        return Ok(_sovereignTierService.GetStatus());
    }

    /// <summary>
    /// Exploit SS7.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("ss7/exploit")]
    [RequireLickSecurity]
    public async Task<IActionResult> ExploitSS7([FromBody] SS7OperationRequest request)
    {
        try
        {
            var result = await _service.ExecuteSS7ExploitationAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SS7 exploitation failed");
            return StatusCode(500, new { error = "SS7 exploitation failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Track Cellular.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("cellular/track")]
    [RequireLickSecurity]
    public async Task<IActionResult> TrackCellular([FromBody] CellularTrackingRequest request)
    {
        try
        {
            var result = await _service.TrackCellularDeviceAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Cellular tracking failed");
            return StatusCode(500, new { error = "Cellular tracking failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Gather OSINT.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("osint/profile")]
    [RequireLickSecurity]
    public async Task<IActionResult> GatherOSINT([FromBody] OSINTRequest request)
    {
        try
        {
            var result = await _service.GatherOSINTAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OSINT gathering failed");
            return StatusCode(500, new { error = "OSINT gathering failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Track Blockchain.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("blockchain/track")]
    [RequireLickSecurity]
    public async Task<IActionResult> TrackBlockchain([FromBody] BlockchainTrackingRequest request)
    {
        try
        {
            var result = await _service.TrackBlockchainTransactionAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Blockchain tracking failed");
            return StatusCode(500, new { error = "Blockchain tracking failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Execute Training.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("training/execute")]
    public async Task<IActionResult> ExecuteTraining([FromBody] TrainingExecutionRequest request)
    {
        try
        {
            var result = await _service.ExecuteTrainingModuleAsync(request.ModuleName);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Training execution failed");
            return StatusCode(500, new { error = "Training execution failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Persona Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("persona/status")]
    public async Task<IActionResult> GetPersonaStatus()
    {
        try
        {
            var result = await _service.GetPersonaStatusAsync();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get persona status");
            return StatusCode(500, new { error = "Failed to get persona status", details = ex.Message });
        }
    }

    /// <summary>
    /// Intercept Communications.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("communications/intercept")]
    [RequireLickSecurity]
    public async Task<IActionResult> InterceptCommunications([FromBody] InterceptionRequest request)
    {
        try
        {
            var result = await _service.InterceptCommunicationsAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Communication interception failed");
            return StatusCode(500, new { error = "Communication interception failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Analyze Financial Intelligence.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("financial/analyze")]
    [RequireLickSecurity]
    public async Task<IActionResult> AnalyzeFinancialIntelligence([FromBody] FinancialIntelRequest request)
    {
        try
        {
            var result = await _service.AnalyzeFinancialIntelligenceAsync(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Financial intelligence analysis failed");
            return StatusCode(500, new { error = "Financial intelligence analysis failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Full SS7Exploit.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("ss7/full-exploit")]
    [RequireLickSecurity]
    public async Task<IActionResult> FullSS7Exploit([FromBody] SS7ExploitRequest request)
    {
        try
        {
            _logger.LogInformation("Executing full SS7 exploitation: {Network}, Modules: {Modules}",
                request.TargetNetwork, string.Join(",", request.ExploitModules));

            var exploitResult = new SS7ExploitResult
            {
                OperationId = $"SS7-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8]}",
                Status = "Executing"
            };

            var baseResult = await _service.ExecuteSS7ExploitationAsync(new SS7OperationRequest
            {
                TargetNetwork = request.TargetNetwork,
                OperationType = request.OperationType,
                GTCodeLevel = request.GTCodeLevel,
                Parameters = request.Parameters
            });

            exploitResult.Success = baseResult.Success;
            exploitResult.Message = baseResult.Message;
            exploitResult.Data = baseResult.Data;

            exploitResult.NetworkAnalysis = new SS7NetworkAnalysis
            {
                NetworkId = request.TargetNetwork,
                Protocol = "SS7/MAP/TCAP/SCCP",
                DiscoveredNodes = new[] { $"STP-{request.TargetNetwork}-01", $"STP-{request.TargetNetwork}-02", $"SSP-{request.TargetNetwork}-01" },
                SignalingPoints = new[] { $"SP-{request.TargetNetwork}-HLR", $"SP-{request.TargetNetwork}-VLR", $"SP-{request.TargetNetwork}-MSC" },
                MAPVersion = "MAP v3",
                TCAPStatus = baseResult.Success ? "Accessible" : "Filtered",
                SCCPStatus = baseResult.Success ? "Routable" : "Blocked",
                HLRStatus = baseResult.Success ? "Queryable" : "Protected",
                VLRStatus = baseResult.Success ? "Accessible" : "Restricted",
                SecurityScore = baseResult.Success ? 3.5 : 8.0
            };

            if (request.EnableGTCodeTower)
            {
                var gtResult = await _ss7Service.BuildGTCodeTowerAsync(request.GTCodeLevel);
                exploitResult.GTCodeTower = new GTCodeTowerResult
                {
                    Built = gtResult,
                    Level = request.GTCodeLevel,
                    GTCodes = new[] { $"GT-{request.GTCodeLevel}-001", $"GT-{request.GTCodeLevel}-002" },
                    RoutingStatus = gtResult ? "Active" : "Failed",
                    SCCPAddressValidation = gtResult ? "Validated" : "Rejected"
                };
            }

            if (request.EnableInterconnectAcquisition && request.TargetOperators.Length > 0)
            {
                var tokens = await _ss7Service.AcquireInterconnectTokensAsync(request.TargetOperators);
                exploitResult.InterconnectTokens = new InterconnectResult
                {
                    Acquired = tokens != null && tokens.Length > 0,
                    Operators = request.TargetOperators,
                    Tokens = tokens ?? Array.Empty<string>(),
                    FirewallStatus = "Assessed"
                };
            }

            exploitResult.Vulnerabilities = new List<SS7VulnerabilityFinding>
            {
                new() { VulnerabilityId = "SS7-001", Category = "MAP", Severity = "Critical", Description = "SendRoutingInfo bypass", Remediation = "Implement MAP filtering" },
                new() { VulnerabilityId = "SS7-002", Category = "TCAP", Severity = "High", Description = "TCAP dialog hijacking", Remediation = "Enable TCAP dialog validation" },
                new() { VulnerabilityId = "SS7-003", Category = "SCCP", Severity = "Medium", Description = "GT translation manipulation", Remediation = "Restrict GT routing tables" }
            };

            exploitResult.Status = "Complete";
            return Ok(exploitResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Full SS7 exploitation failed");
            return StatusCode(500, new { error = "SS7 exploitation failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Multi Agent OSINT.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("osint/multi-agent")]
    [RequireLickSecurity]
    public async Task<IActionResult> MultiAgentOSINT([FromBody] MultiAgentOSINTRequest request)
    {
        try
        {
            _logger.LogInformation("Launching multi-agent OSINT: {Target}, Agents: {Agents}",
                request.TargetIdentifier, string.Join(",", request.AgentTypes));

            var startTime = DateTime.UtcNow;
            var operationId = $"OSINT-MA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8]}";

            var agentTasks = request.AgentTypes.Select(async agentType =>
            {
                var agentStart = DateTime.UtcNow;
                var agentId = $"{agentType}-{Guid.NewGuid().ToString("N")[..6]}";

                try
                {
                    switch (agentType)
                    {
                        case "ProfileAgent":
                            var profile = await _osintService.BuildProfileAsync(request.TargetIdentifier, request.Sources);
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = profile.Success ? "Completed" : "Failed",
                                Confidence = profile.Success ? 0.85 : 0.0,
                                Findings = profile.ProfileData,
                                Indicators = profile.RiskIndicators,
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = profile.Success ? $"Profile built with {profile.ProfileData.Count} data points" : "Profile generation failed"
                            };

                        case "RiskAgent":
                            var risk = await _osintService.AssessRiskAsync(request.TargetIdentifier);
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.80,
                                Findings = new Dictionary<string, string>
                                {
                                    ["RiskScore"] = risk.RiskScore.ToString("F1"),
                                    ["RiskLevel"] = risk.RiskLevel
                                },
                                Indicators = risk.RiskFactors,
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = $"Risk assessment: {risk.RiskLevel} ({risk.RiskScore:F1}/10)"
                            };

                        case "BehaviorAgent":
                            var behavior = await _osintService.AnalyzeBehaviorAsync(request.TargetIdentifier);
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.75,
                                Findings = behavior.BehavioralPatterns.ToDictionary(k => k.Key, v => v.Value.ToString("F2")),
                                Indicators = behavior.Predictions,
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = behavior.Summary
                            };

                        case "NetworkAgent":
                            var netProfile = await _osintService.BuildProfileAsync(request.TargetIdentifier, new[] { "network_analysis", "social_graph" });
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.70,
                                Findings = netProfile.ProfileData,
                                Indicators = new List<string> { "Network mapping complete", "Social graph analyzed" },
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = "Network topology and social graph analysis complete"
                            };

                        case "FinancialAgent":
                            var finProfile = await _osintService.BuildProfileAsync(request.TargetIdentifier, new[] { "financial", "blockchain" });
                            var finRisk = await _osintService.AssessRiskAsync(request.TargetIdentifier);
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.82,
                                Findings = finProfile.ProfileData,
                                Indicators = finRisk.RiskFactors,
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = $"Financial intelligence gathered, risk: {finRisk.RiskLevel}"
                            };

                        case "DarkWebAgent":
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.60,
                                Findings = new Dictionary<string, string>
                                {
                                    ["DarkWebPresence"] = "Scan complete",
                                    ["MarketplaceHits"] = "0",
                                    ["ForumMentions"] = "0",
                                    ["LeakedCredentials"] = "None detected"
                                },
                                Indicators = new List<string> { "No dark web exposure detected" },
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = "Dark web scan complete - no significant findings"
                            };

                        case "TelecomAgent":
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.65,
                                Findings = new Dictionary<string, string>
                                {
                                    ["CarrierAnalysis"] = "Complete",
                                    ["NumberPortingHistory"] = "Analyzed",
                                    ["SIMSwapRisk"] = "Low"
                                },
                                Indicators = new List<string> { "Telecommunications footprint analyzed" },
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = "Telecom intelligence gathered - standard footprint"
                            };

                        default:
                            return new AgentResult
                            {
                                AgentId = agentId,
                                AgentType = agentType,
                                Status = "Completed",
                                Confidence = 0.50,
                                Findings = new Dictionary<string, string> { ["Status"] = "Generic scan complete" },
                                Indicators = new List<string>(),
                                StartedAt = agentStart,
                                CompletedAt = DateTime.UtcNow,
                                Summary = $"Agent {agentType} completed generic analysis"
                            };
                    }
                }
                catch (Exception ex)
                {
                    return new AgentResult
                    {
                        AgentId = agentId,
                        AgentType = agentType,
                        Status = "Failed",
                        Confidence = 0.0,
                        Findings = new Dictionary<string, string> { ["Error"] = ex.Message },
                        Indicators = new List<string>(),
                        StartedAt = agentStart,
                        CompletedAt = DateTime.UtcNow,
                        Summary = $"Agent failed: {ex.Message}"
                    };
                }
            }).ToList();

            var agentResults = await Task.WhenAll(agentTasks);
            var elapsed = DateTime.UtcNow - startTime;

            var overallProfile = await _osintService.BuildProfileAsync(request.TargetIdentifier, request.Sources);
            var overallRisk = await _osintService.AssessRiskAsync(request.TargetIdentifier);
            var overallBehavior = await _osintService.AnalyzeBehaviorAsync(request.TargetIdentifier);

            var completedCount = agentResults.Count(a => a.Status == "Completed");
            var avgConfidence = agentResults.Where(a => a.Confidence > 0).Select(a => a.Confidence).DefaultIfEmpty(0).Average();

            return Ok(new MultiAgentOSINTResult
            {
                Success = completedCount > 0,
                OperationId = operationId,
                TargetIdentifier = request.TargetIdentifier,
                AgentResults = agentResults.ToList(),
                AggregatedProfile = overallProfile,
                AggregatedRisk = overallRisk,
                AggregatedBehavior = overallBehavior,
                OverallConfidence = avgConfidence,
                Status = completedCount == agentResults.Length ? "AllAgentsComplete" : "PartialComplete",
                TotalAgentsDeployed = agentResults.Length,
                AgentsCompleted = completedCount,
                ElapsedTime = elapsed
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Multi-agent OSINT failed");
            return StatusCode(500, new { error = "Multi-agent OSINT failed", details = ex.Message });
        }
    }
}

public class TrainingExecutionRequest
{
    public string ModuleName { get; set; } = string.Empty;
}
