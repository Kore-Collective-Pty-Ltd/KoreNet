using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Net.Http;
using System.Text;
using System.Text.Json;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Route("api/bff")]
[Authorize]
public class CardPortalBFFController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<CardPortalBFFController> _logger;
    private readonly IConfiguration _configuration;

    public CardPortalBFFController(
        IHttpClientFactory httpClientFactory,
        ILogger<CardPortalBFFController> logger,
        IConfiguration configuration)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _configuration = configuration;
    }

    /// <summary>
    /// </summary>
    [HttpGet("whoami")]
    public IActionResult WhoAmI()
    {
        var claims = User.Claims.Select(c => new { c.Type, c.Value }).ToList();
        var email = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
        var issuer = User.Claims.FirstOrDefault(c => c.Type == "iss")?.Value;
        var audience = User.Claims.FirstOrDefault(c => c.Type == "aud")?.Value;
        
        return Ok(new
        {
            authenticated = User.Identity?.IsAuthenticated ?? false,
            email = email,
            issuer = issuer,
            audience = audience,
            claimCount = claims.Count
        });
    }

    /// <summary>
    /// </summary>
    [HttpGet("cards")]
    public async Task<IActionResult> GetUserCards()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var client = _httpClientFactory.CreateClient("KoreCardAPI");
            var response = await client.GetAsync($"/v1/cards?email={userEmail}");

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError($"KoreCard API error: {response.StatusCode}");
                
                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                {
                    return Ok(new { cards = new object[] { } });
                }
                
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch cards" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching user cards");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("cards/{cardId}")]
    public async Task<IActionResult> GetCardDetails(string cardId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{cardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return StatusCode((int)cardResponse.StatusCode, new { error = "Card not found" });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);

            var cardEmail = card.GetProperty("cardholderEmail").GetString();
            if (cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return Forbid();
            }

            var quantumClient = _httpClientFactory.CreateClient("QuantumAPI");
            var vaultId = card.GetProperty("pairedVault").GetString();
            var vaultResponse = await quantumClient.GetAsync($"/api/vaults/{vaultId}/balance");

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var txResponse = await koreNetClient.GetAsync($"/v1/transactions?cardId={cardId}&limit=50");

            var fraudClient = _httpClientFactory.CreateClient("FraudDetectionAPI");
            var fraudResponse = await fraudClient.GetAsync($"/api/fraud/score/{cardId}");

            var result = new
            {
                card = card,
                vaultBalance = vaultResponse.IsSuccessStatusCode ? await vaultResponse.Content.ReadAsStringAsync() : null,
                transactions = txResponse.IsSuccessStatusCode ? await txResponse.Content.ReadAsStringAsync() : null,
                fraudScore = fraudResponse.IsSuccessStatusCode ? await fraudResponse.Content.ReadAsStringAsync() : null
            };

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching card details for {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("cards/{cardId}/cvv")]
    public async Task<IActionResult> GenerateDynamicCVV(string cardId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{cardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { error = "Card not found" });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            var cardEmail = card.GetProperty("cardholderEmail").GetString();

            if (cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return Forbid();
            }

            var cvvResponse = await koreCardClient.PostAsync($"/v1/cards/{cardId}/security/dcvv", 
                new StringContent("{}", Encoding.UTF8, "application/json"));

            if (!cvvResponse.IsSuccessStatusCode)
            {
                return StatusCode((int)cvvResponse.StatusCode, new { error = "Failed to generate CVV" });
            }

            var cvvData = await cvvResponse.Content.ReadAsStringAsync();

            await LogAuditEvent("CVV_GENERATED", cardId, userEmail);

            return Content(cvvData, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error generating CVV for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("cards/{cardId}/freeze")]
    public async Task<IActionResult> FreezeCard(string cardId, [FromBody] FreezeRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{cardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { error = "Card not found" });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            var cardEmail = card.GetProperty("cardholderEmail").GetString();

            if (cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return Forbid();
            }

            var endpoint = request.Freeze ? $"/v1/cards/{cardId}/freeze" : $"/v1/cards/{cardId}/unfreeze";
            var freezeResponse = await koreCardClient.PostAsync(
                endpoint,
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!freezeResponse.IsSuccessStatusCode)
            {
                return StatusCode((int)freezeResponse.StatusCode, new { error = "Failed to update card status" });
            }

            await LogAuditEvent(request.Freeze ? "CARD_FROZEN" : "CARD_UNFROZEN", cardId, userEmail);

            var result = await freezeResponse.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error freezing/unfreezing card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("cards/{cardId}/limits")]
    public async Task<IActionResult> UpdateLimits(string cardId, [FromBody] LimitsRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{cardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { error = "Card not found" });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            var cardEmail = card.GetProperty("cardholderEmail").GetString();

            if (cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return Forbid();
            }

            var limitsResponse = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/controls/limits",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!limitsResponse.IsSuccessStatusCode)
            {
                return StatusCode((int)limitsResponse.StatusCode, new { error = "Failed to update limits" });
            }

            await LogAuditEvent("LIMITS_UPDATED", cardId, userEmail);

            var result = await limitsResponse.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error updating limits for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("ecosystem/status")]
    public async Task<IActionResult> GetEcosystemStatus()
    {
        try
        {
            var tasks = new List<Task<(string service, bool healthy)>>
            {
                CheckServiceHealth("Blockchain", "BlockchainAPI", "/health"),
                CheckServiceHealth("Oracle", "OracleAPI", "/health"),
                CheckServiceHealth("Settlement", "SettlementAPI", "/health"),
                CheckServiceHealth("Treasury", "TreasuryAPI", "/health"),
                CheckServiceHealth("Governance", "GovernanceAPI", "/health"),
                CheckServiceHealth("Compliance", "ComplianceAPI", "/health"),
                CheckServiceHealth("Escrow", "EscrowAPI", "/health"),
                CheckServiceHealth("KoreRouter", "KoreRouterAPI", "/health"),
                CheckServiceHealth("KoreNow", "KoreNowAPI", "/health"),
                CheckServiceHealth("KoreID", "KoreIDAPI", "/health"),
                CheckServiceHealth("KorePulse", "KorePulseAPI", "/health"),
                CheckServiceHealth("PayLockX", "PayLockXAPI", "/health"),
                CheckServiceHealth("FraudDetection", "FraudDetectionAPI", "/health")
            };

            var results = await Task.WhenAll(tasks);

            var status = results.ToDictionary(r => r.service, r => r.healthy);

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                services = status,
                overallHealth = status.Values.All(h => h) ? "healthy" : "degraded"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking ecosystem status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    private async Task<(string service, bool healthy)> CheckServiceHealth(string serviceName, string clientName, string healthPath)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(clientName);
            var response = await client.GetAsync(healthPath);
            return (serviceName, response.IsSuccessStatusCode);
        }
        catch
        {
            return (serviceName, false);
        }
    }

    private string? GetEmailFromClaims()
    {
        var claimTypes = new[]
        {
            "email",
            System.Security.Claims.ClaimTypes.Email,
            "http://schemas.xmlsoap.org/2005/05/identity/claims/emailaddress",
            "preferred_username",
            "upn",
            "emails"
        };

        foreach (var claimType in claimTypes)
        {
            var value = User.Claims.FirstOrDefault(c => c.Type == claimType)?.Value;
            if (!string.IsNullOrEmpty(value) && value.Contains("@"))
            {
                return value;
            }
        }

        return null;
    }

    private async Task LogAuditEvent(string eventType, string cardId, string userEmail)
    {
        try
        {
            var complianceClient = _httpClientFactory.CreateClient("ComplianceAPI");
            var auditLog = new
            {
                eventType,
                cardId,
                userEmail,
                timestamp = DateTime.UtcNow,
                ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString()
            };

            await complianceClient.PostAsync(
                "/api/audit/log",
                new StringContent(JsonSerializer.Serialize(auditLog), Encoding.UTF8, "application/json")
            );
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to log audit event");
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("accounts")]
    public async Task<IActionResult> GetUserAccounts()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.GetAsync($"/v1/accounts?email={userEmail}");

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError($"Quantum API error: {response.StatusCode}");
                
                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                {
                    return Ok(new { accounts = new object[] { } });
                }
                
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch accounts" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching user accounts");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("accounts/{accountId}/transactions")]
    public async Task<IActionResult> GetAccountTransactions(string accountId, [FromQuery] int limit = 50)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.GetAsync($"/v1/transactions?accountId={accountId}&limit={limit}");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch transactions" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching transactions for account {accountId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("vaults")]
    public async Task<IActionResult> GetUserVaults()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.GetAsync($"/vault/get-vaults?email={userEmail}");

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError($"Quantum API error: {response.StatusCode}");
                
                if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
                {
                    return Ok(new { vaults = new object[] { } });
                }
                
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch vaults" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching user vaults");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("vaults/{vaultId}")]
    public async Task<IActionResult> GetVaultDetails(string vaultId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var quantumClient = _httpClientFactory.CreateClient("QuantumAPI");
            var vaultResponse = await quantumClient.GetAsync($"/api/vaults/{vaultId}");

            if (!vaultResponse.IsSuccessStatusCode)
            {
                return StatusCode((int)vaultResponse.StatusCode, new { error = "Vault not found" });
            }

            var vaultData = await vaultResponse.Content.ReadAsStringAsync();
            var vault = JsonSerializer.Deserialize<JsonElement>(vaultData);

            var balanceResponse = await quantumClient.GetAsync($"/api/vaults/{vaultId}/balance");
            var transactionsResponse = await quantumClient.GetAsync($"/api/vaults/{vaultId}/transactions?limit=50");

            var result = new
            {
                vault = vault,
                balance = balanceResponse.IsSuccessStatusCode ? await balanceResponse.Content.ReadAsStringAsync() : null,
                transactions = transactionsResponse.IsSuccessStatusCode ? await transactionsResponse.Content.ReadAsStringAsync() : null
            };

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching vault details for {vaultId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("vaults/{vaultId}/transfer")]
    public async Task<IActionResult> InitiateVaultTransfer(string vaultId, [FromBody] VaultTransferRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var quantumClient = _httpClientFactory.CreateClient("QuantumAPI");
            var transferResponse = await quantumClient.PostAsync(
                $"/api/vaults/{vaultId}/transfer",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!transferResponse.IsSuccessStatusCode)
            {
                return StatusCode((int)transferResponse.StatusCode, new { error = "Transfer failed" });
            }

            await LogAuditEvent("VAULT_TRANSFER", vaultId, userEmail);

            var result = await transferResponse.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error initiating transfer for vault {vaultId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }
}

public record FreezeRequest(bool Freeze, string? Reason);
public record LimitsRequest(decimal? DailyLimit, decimal? MonthlyLimit, decimal? TransactionLimit);
public record VaultTransferRequest(string ToVaultId, decimal Amount, string Currency, string? Reference);
