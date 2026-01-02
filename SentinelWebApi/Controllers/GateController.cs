using Microsoft.AspNetCore.Mvc;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace SentinelWebApi.Controllers;

/// <summary>
/// Sentinel Gate API - Policy Authority for Genesis Execution Gating
/// Provides authorization, acknowledgment, and status endpoints for tier-based action control.
/// </summary>
[ApiController]
[Route("api/[controller]")]
public class GateController : ControllerBase
{
    private readonly ILogger<GateController> _logger;
    private readonly IGateDecisionStore _decisionStore;
    private readonly ITierPolicyService _tierPolicyService;
    private readonly IConfiguration _configuration;

    // JWT signing key - in production, this MUST come from Azure Key Vault
    private static readonly string JwtSigningKey;
    
    static GateController()
    {
        var key = Environment.GetEnvironmentVariable("GATE_JWT_SIGNING_KEY");
        if (string.IsNullOrEmpty(key))
        {
            throw new InvalidOperationException(
                "GATE_JWT_SIGNING_KEY environment variable is required. " +
                "This key must be configured in Azure Key Vault for production deployments.");
        }
        JwtSigningKey = key;
    }
    
    /// <summary>
    /// Sanitizes user input for safe logging by removing newlines and control characters
    /// to prevent log injection/forging attacks.
    /// </summary>
    private static string SanitizeForLog(string? input)
    {
        if (string.IsNullOrEmpty(input))
            return "unknown";
        
        // Remove newlines and carriage returns to prevent log forging
        // Also remove other control characters that could affect log parsing
        return input
            .Replace("\r", "")
            .Replace("\n", "")
            .Replace("\t", " ")
            .Replace("\0", "");
    }

    public GateController(
        ILogger<GateController> logger,
        IGateDecisionStore decisionStore,
        ITierPolicyService tierPolicyService,
        IConfiguration configuration)
    {
        _logger = logger;
        _decisionStore = decisionStore;
        _tierPolicyService = tierPolicyService;
        _configuration = configuration;
    }

    /// <summary>
    /// POST /gate/authorize - Request authorization for an action
    /// </summary>
    [HttpPost("authorize")]
    public async Task<IActionResult> Authorize([FromBody] GateAuthorizeRequest request)
    {
        try
        {
                        _logger.LogInformation("Gate authorization request for action {ActionType} from {Service}",
                            SanitizeForLog(request.ActionType), SanitizeForLog(request.Context?.Service));

            // Validate request
            if (string.IsNullOrEmpty(request.ActionType))
            {
                return BadRequest(new { error = "ActionType is required" });
            }

            if (string.IsNullOrEmpty(request.IntentHash))
            {
                return BadRequest(new { error = "IntentHash is required for authorization" });
            }

            // Generate action ID
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            // Determine tier based on action type and context
            var tier = await _tierPolicyService.DetermineTierAsync(request.ActionType, request.TierHint, request.Context);

            // Determine decision based on tier
            var decision = DetermineDecision(tier, request.ActionType);

            // Generate decision token
            var expiresAt = DateTime.UtcNow.AddMinutes(15);
            var decisionToken = GenerateDecisionToken(actionId, request, tier, decision, expiresAt);

            // Store decision for audit
            var gateDecision = new GateDecision
            {
                ActionId = actionId,
                ActionType = request.ActionType,
                Tier = tier,
                Decision = decision,
                IntentHash = request.IntentHash,
                RunId = request.Context?.RunId,
                CallerService = request.Context?.Service,
                DecisionToken = decisionToken,
                ExpiresAt = expiresAt,
                CreatedAt = DateTime.UtcNow,
                Context = request.Context
            };

            await _decisionStore.StoreDecisionAsync(gateDecision);

            _logger.LogInformation("Gate decision for {ActionId}: {Decision} (Tier {Tier})",
                actionId, decision, tier);

            var reason = decision switch
            {
                "ALLOW" => "Action authorized based on tier policy",
                "REQUIRE_ACK" => $"Tier {tier} action requires human acknowledgment",
                "DENY" => "Action denied by policy",
                _ => "Unknown decision"
            };

            return Ok(new GateAuthorizeResponse
            {
                Decision = decision,
                Tier = tier,
                DecisionToken = decisionToken,
                ExpiresAt = expiresAt,
                Reason = reason,
                ActionId = actionId
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing gate authorization");
            return StatusCode(500, new { error = "Gate authorization failed" });
        }
    }

    /// <summary>
    /// POST /gate/ack - Acknowledge a Tier A action requiring human approval
    /// </summary>
    [HttpPost("ack")]
    public async Task<IActionResult> Acknowledge([FromBody] GateAckRequest request)
    {
        try
        {
                        _logger.LogInformation("Gate ACK request for action {ActionId} by {Approver}",
                            SanitizeForLog(request.ActionId), SanitizeForLog(request.HumanApprover));

            // Validate request
            if (string.IsNullOrEmpty(request.ActionId))
            {
                return BadRequest(new { error = "ActionId is required" });
            }

            if (string.IsNullOrEmpty(request.DecisionToken))
            {
                return BadRequest(new { error = "DecisionToken is required" });
            }

            if (string.IsNullOrEmpty(request.HumanApprover))
            {
                return BadRequest(new { error = "HumanApprover is required" });
            }

            // Validate decision token
            var tokenValidation = ValidateDecisionToken(request.DecisionToken);
            if (!tokenValidation.IsValid)
            {
                _logger.LogWarning("Invalid decision token for ACK: {Error}", SanitizeForLog(tokenValidation.Error));
                return BadRequest(new { error = "Invalid decision token", details = tokenValidation.Error });
            }

            // Verify action ID matches token
            if (tokenValidation.ActionId != request.ActionId)
            {
                return BadRequest(new { error = "ActionId does not match decision token" });
            }

            // Verify token hasn't expired
            if (tokenValidation.ExpiresAt < DateTime.UtcNow)
            {
                return BadRequest(new { error = "Decision token has expired" });
            }

            // Validate approver is authorized
            var requiredApprover = Environment.GetEnvironmentVariable("REQUIRED_HUMAN_APPROVER") ?? "Bryan Maiden";
            var validApprovers = new[] { requiredApprover, "Bryan Maiden", "GeneralBenjii", "Lara", "Luke" };
            if (!validApprovers.Contains(request.HumanApprover))
            {
                _logger.LogWarning("Unauthorized approver: {Approver}", SanitizeForLog(request.HumanApprover));
                return StatusCode(403, new { error = "Unauthorized approver", approver = request.HumanApprover });
            }

            // Generate ACK token
            var ackExpiresAt = DateTime.UtcNow.AddMinutes(30);
            var ackToken = GenerateAckToken(request.ActionId, request.HumanApprover, request.HumanAckMethod, ackExpiresAt);
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            // Store ACK for audit
            var gateAck = new GateAck
            {
                ActionId = request.ActionId,
                HumanApprover = request.HumanApprover,
                HumanAckMethod = request.HumanAckMethod,
                HumanAckSignature = request.HumanAckSignature,
                AckToken = ackToken,
                AuditRef = auditRef,
                ExpiresAt = ackExpiresAt,
                CreatedAt = DateTime.UtcNow
            };

            await _decisionStore.StoreAckAsync(gateAck);

                        _logger.LogInformation("Gate ACK granted for {ActionId} by {Approver}, AuditRef: {AuditRef}",
                            SanitizeForLog(request.ActionId), SanitizeForLog(request.HumanApprover), auditRef);

            return Ok(new GateAckResponse
            {
                Decision = "ALLOW",
                AckToken = ackToken,
                ExpiresAt = ackExpiresAt,
                AuditRef = auditRef
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing gate ACK");
            return StatusCode(500, new { error = "Gate ACK failed" });
        }
    }

    /// <summary>
    /// GET /gate/status/{actionId} - Get status of a gate decision
    /// </summary>
    [HttpGet("status/{actionId}")]
    public async Task<IActionResult> GetStatus(string actionId)
    {
        try
        {
            _logger.LogInformation("Gate status request for action {ActionId}", SanitizeForLog(actionId));

            var decision = await _decisionStore.GetDecisionAsync(actionId);
            if (decision == null)
            {
                return NotFound(new { error = "Action not found", actionId });
            }

            var ack = await _decisionStore.GetAckAsync(actionId);

            return Ok(new GateStatusResponse
            {
                ActionId = actionId,
                ActionType = decision.ActionType,
                Tier = decision.Tier,
                Decision = decision.Decision,
                IntentHash = decision.IntentHash,
                RunId = decision.RunId,
                CallerService = decision.CallerService,
                DecisionExpiresAt = decision.ExpiresAt,
                DecisionCreatedAt = decision.CreatedAt,
                IsAcknowledged = ack != null,
                AckApprover = ack?.HumanApprover,
                AckMethod = ack?.HumanAckMethod,
                AckAuditRef = ack?.AuditRef,
                AckExpiresAt = ack?.ExpiresAt,
                AckCreatedAt = ack?.CreatedAt
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting gate status");
            return StatusCode(500, new { error = "Failed to get gate status" });
        }
    }

    /// <summary>
    /// POST /gate/validate-token - Validate a decision or ACK token
    /// </summary>
    [HttpPost("validate-token")]
    public IActionResult ValidateToken([FromBody] ValidateTokenRequest request)
    {
        try
        {
            var validation = ValidateDecisionToken(request.Token);
            
            return Ok(new
            {
                isValid = validation.IsValid,
                actionId = validation.ActionId,
                actionType = validation.ActionType,
                tier = validation.Tier,
                decision = validation.Decision,
                expiresAt = validation.ExpiresAt,
                error = validation.Error
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating token");
            return StatusCode(500, new { error = "Token validation failed" });
        }
    }

    private string DetermineDecision(string tier, string actionType)
    {
        // Tier A always requires human ACK
        if (tier == "A")
        {
            return "REQUIRE_ACK";
        }

        // Destructive actions always require ACK regardless of tier
        var destructiveActions = new[] { "DISSOLVE", "WIPE", "NET", "REBALANCE" };
        if (destructiveActions.Contains(actionType))
        {
            return "REQUIRE_ACK";
        }

        // Tier B may require ACK based on amount (handled by tier policy)
        if (tier == "B")
        {
            // For now, allow Tier B but this could be configurable
            return "ALLOW";
        }

        // Tier C and D are auto-allowed
        return "ALLOW";
    }

    private string GenerateDecisionToken(string actionId, GateAuthorizeRequest request, string tier, string decision, DateTime expiresAt)
    {
        var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(JwtSigningKey));
        var credentials = new SigningCredentials(key, SecurityAlgorithms.HmacSha256);

        var claims = new[]
        {
            new Claim("actionId", actionId),
            new Claim("actionType", request.ActionType),
            new Claim("tier", tier),
            new Claim("decision", decision),
            new Claim("intentHash", request.IntentHash),
            new Claim("runId", request.Context?.RunId ?? ""),
            new Claim("callerService", request.Context?.Service ?? ""),
            new Claim("tokenType", "decision")
        };

        var token = new JwtSecurityToken(
            issuer: "sentinel.korenet.cloud",
            audience: "korenet-executors",
            claims: claims,
            expires: expiresAt,
            signingCredentials: credentials
        );

        return new JwtSecurityTokenHandler().WriteToken(token);
    }

    private string GenerateAckToken(string actionId, string approver, string ackMethod, DateTime expiresAt)
    {
        var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(JwtSigningKey));
        var credentials = new SigningCredentials(key, SecurityAlgorithms.HmacSha256);

        var claims = new[]
        {
            new Claim("actionId", actionId),
            new Claim("approver", approver),
            new Claim("ackMethod", ackMethod ?? "MANUAL_UI"),
            new Claim("tokenType", "ack")
        };

        var token = new JwtSecurityToken(
            issuer: "sentinel.korenet.cloud",
            audience: "korenet-executors",
            claims: claims,
            expires: expiresAt,
            signingCredentials: credentials
        );

        return new JwtSecurityTokenHandler().WriteToken(token);
    }

    private TokenValidationResult ValidateDecisionToken(string token)
    {
        try
        {
            var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(JwtSigningKey));
            var handler = new JwtSecurityTokenHandler();

            var validationParameters = new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = "sentinel.korenet.cloud",
                ValidateAudience = true,
                ValidAudience = "korenet-executors",
                ValidateLifetime = true,
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = key,
                ClockSkew = TimeSpan.FromMinutes(1)
            };

            var principal = handler.ValidateToken(token, validationParameters, out var validatedToken);
            var jwtToken = (JwtSecurityToken)validatedToken;

            return new TokenValidationResult
            {
                IsValid = true,
                ActionId = jwtToken.Claims.FirstOrDefault(c => c.Type == "actionId")?.Value,
                ActionType = jwtToken.Claims.FirstOrDefault(c => c.Type == "actionType")?.Value,
                Tier = jwtToken.Claims.FirstOrDefault(c => c.Type == "tier")?.Value,
                Decision = jwtToken.Claims.FirstOrDefault(c => c.Type == "decision")?.Value,
                ExpiresAt = jwtToken.ValidTo
            };
        }
        catch (SecurityTokenExpiredException)
        {
            return new TokenValidationResult { IsValid = false, Error = "Token has expired" };
        }
        catch (SecurityTokenInvalidSignatureException)
        {
            return new TokenValidationResult { IsValid = false, Error = "Invalid token signature" };
        }
        catch (Exception ex)
        {
            return new TokenValidationResult { IsValid = false, Error = ex.Message };
        }
    }
}

#region Request/Response Models

public class GateAuthorizeRequest
{
    [JsonPropertyName("actionType")]
    public string ActionType { get; set; } = string.Empty;

    [JsonPropertyName("tierHint")]
    public string? TierHint { get; set; }

    [JsonPropertyName("intentHash")]
    public string IntentHash { get; set; } = string.Empty;

    [JsonPropertyName("context")]
    public GateContext? Context { get; set; }
}

public class GateContext
{
    [JsonPropertyName("runId")]
    public string? RunId { get; set; }

    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }

    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    [JsonPropertyName("amount")]
    public decimal? Amount { get; set; }

    [JsonPropertyName("currency")]
    public string? Currency { get; set; }

    [JsonPropertyName("service")]
    public string? Service { get; set; }
}

public class GateAuthorizeResponse
{
    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    [JsonPropertyName("tier")]
    public string Tier { get; set; } = string.Empty;

    [JsonPropertyName("decisionToken")]
    public string DecisionToken { get; set; } = string.Empty;

    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;

    [JsonPropertyName("actionId")]
    public string ActionId { get; set; } = string.Empty;
}

public class GateAckRequest
{
    [JsonPropertyName("actionId")]
    public string ActionId { get; set; } = string.Empty;

    [JsonPropertyName("decisionToken")]
    public string DecisionToken { get; set; } = string.Empty;

    [JsonPropertyName("humanApprover")]
    public string HumanApprover { get; set; } = string.Empty;

    [JsonPropertyName("humanAckMethod")]
    public string HumanAckMethod { get; set; } = "MANUAL_UI";

    [JsonPropertyName("humanAckSignature")]
    public string? HumanAckSignature { get; set; }
}

public class GateAckResponse
{
    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    [JsonPropertyName("ackToken")]
    public string AckToken { get; set; } = string.Empty;

    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    [JsonPropertyName("auditRef")]
    public string AuditRef { get; set; } = string.Empty;
}

public class GateStatusResponse
{
    [JsonPropertyName("actionId")]
    public string ActionId { get; set; } = string.Empty;

    [JsonPropertyName("actionType")]
    public string ActionType { get; set; } = string.Empty;

    [JsonPropertyName("tier")]
    public string Tier { get; set; } = string.Empty;

    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    [JsonPropertyName("intentHash")]
    public string IntentHash { get; set; } = string.Empty;

    [JsonPropertyName("runId")]
    public string? RunId { get; set; }

    [JsonPropertyName("callerService")]
    public string? CallerService { get; set; }

    [JsonPropertyName("decisionExpiresAt")]
    public DateTime DecisionExpiresAt { get; set; }

    [JsonPropertyName("decisionCreatedAt")]
    public DateTime DecisionCreatedAt { get; set; }

    [JsonPropertyName("isAcknowledged")]
    public bool IsAcknowledged { get; set; }

    [JsonPropertyName("ackApprover")]
    public string? AckApprover { get; set; }

    [JsonPropertyName("ackMethod")]
    public string? AckMethod { get; set; }

    [JsonPropertyName("ackAuditRef")]
    public string? AckAuditRef { get; set; }

    [JsonPropertyName("ackExpiresAt")]
    public DateTime? AckExpiresAt { get; set; }

    [JsonPropertyName("ackCreatedAt")]
    public DateTime? AckCreatedAt { get; set; }
}

public class ValidateTokenRequest
{
    [JsonPropertyName("token")]
    public string Token { get; set; } = string.Empty;
}

#endregion

#region Internal Models

public class GateDecision
{
    public string ActionId { get; set; } = string.Empty;
    public string ActionType { get; set; } = string.Empty;
    public string Tier { get; set; } = string.Empty;
    public string Decision { get; set; } = string.Empty;
    public string IntentHash { get; set; } = string.Empty;
    public string? RunId { get; set; }
    public string? CallerService { get; set; }
    public string DecisionToken { get; set; } = string.Empty;
    public DateTime ExpiresAt { get; set; }
    public DateTime CreatedAt { get; set; }
    public GateContext? Context { get; set; }
}

public class GateAck
{
    public string ActionId { get; set; } = string.Empty;
    public string HumanApprover { get; set; } = string.Empty;
    public string HumanAckMethod { get; set; } = string.Empty;
    public string? HumanAckSignature { get; set; }
    public string AckToken { get; set; } = string.Empty;
    public string AuditRef { get; set; } = string.Empty;
    public DateTime ExpiresAt { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class TokenValidationResult
{
    public bool IsValid { get; set; }
    public string? ActionId { get; set; }
    public string? ActionType { get; set; }
    public string? Tier { get; set; }
    public string? Decision { get; set; }
    public DateTime ExpiresAt { get; set; }
    public string? Error { get; set; }
}

#endregion

#region Service Interfaces

public interface IGateDecisionStore
{
    Task StoreDecisionAsync(GateDecision decision);
    Task<GateDecision?> GetDecisionAsync(string actionId);
    Task StoreAckAsync(GateAck ack);
    Task<GateAck?> GetAckAsync(string actionId);
}

public interface ITierPolicyService
{
    Task<string> DetermineTierAsync(string actionType, string? tierHint, GateContext? context);
}

#endregion
