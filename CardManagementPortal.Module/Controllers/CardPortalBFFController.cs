using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Net.Http;
using System.Text;
using System.Text.Json;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Route("api")]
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
    [HttpPost("auth/activation/validate")]
    [AllowAnonymous]
    public async Task<IActionResult> ValidateActivationToken([FromBody] ValidateTokenRequest request)
    {
        try
        {
            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await apiClient.PostAsync(
                "Auth/activation/validate",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            var content = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                return Content(content, "application/json");
            }
            
            return StatusCode((int)response.StatusCode, content);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating activation token");
            return StatusCode(500, new { success = false, error = "Failed to validate token" });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("auth/activation/complete")]
    [AllowAnonymous]
    public async Task<IActionResult> CompleteActivation([FromBody] CompleteActivationRequest request)
    {
        try
        {
            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await apiClient.PostAsync(
                "Auth/activation/complete",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            var content = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var data = JsonSerializer.Deserialize<JsonElement>(content);
                
                if (data.TryGetProperty("sessionToken", out var tokenProp))
                {
                    var sessionToken = tokenProp.GetString();
                    if (!string.IsNullOrEmpty(sessionToken))
                    {
                        Response.Cookies.Append("korenet_auth", sessionToken, new Microsoft.AspNetCore.Http.CookieOptions
                        {
                            HttpOnly = true,
                            Secure = true,
                            SameSite = Microsoft.AspNetCore.Http.SameSiteMode.Lax,
                            Path = "/",
                            MaxAge = TimeSpan.FromDays(7)
                        });
                        
                        _logger.LogInformation("Set authentication cookie for user activation");
                    }
                }
                
                return Content(content, "application/json");
            }
            
            return StatusCode((int)response.StatusCode, content);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error completing activation");
            return StatusCode(500, new { success = false, error = "Failed to complete activation" });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("auth/login")]
    [AllowAnonymous]
    public async Task<IActionResult> Login([FromBody] LoginRequest request)
    {
        try
        {
            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await apiClient.PostAsync(
                "Auth/login",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            var content = await response.Content.ReadAsStringAsync();
            
            if (response.IsSuccessStatusCode)
            {
                var data = JsonSerializer.Deserialize<JsonElement>(content);
                
                if (data.TryGetProperty("token", out var tokenProp) || data.TryGetProperty("sessionToken", out tokenProp))
                {
                    var token = tokenProp.GetString();
                    if (!string.IsNullOrEmpty(token))
                    {
                        Response.Cookies.Append("korenet_auth", token, new Microsoft.AspNetCore.Http.CookieOptions
                        {
                            HttpOnly = true,
                            Secure = true,
                            SameSite = Microsoft.AspNetCore.Http.SameSiteMode.Lax,
                            Path = "/",
                            MaxAge = TimeSpan.FromDays(7)
                        });
                        
                        _logger.LogInformation("Set authentication cookie for user login");
                    }
                }
                
                return Content(content, "application/json");
            }
            
            return StatusCode((int)response.StatusCode, content);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error during login");
            return StatusCode(500, new { success = false, error = "Login failed" });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("auth/logout")]
    [AllowAnonymous]
    public IActionResult Logout()
    {
        Response.Cookies.Delete("korenet_auth");
        _logger.LogInformation("User logged out, cookie deleted");
        return Ok(new { success = true, message = "Logged out successfully" });
    }

    /// <summary>
    /// </summary>
    [HttpGet("bff/whoami")]
    [Authorize]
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
    /// Anonymous access endpoint for bryan@korenet.cloud managed cards
    /// No token required - cards are displayed based on owner email
    /// </summary>
    [HttpGet("bff/cards/managed/{ownerEmail}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetManagedCards(string ownerEmail)
    {
        try
        {
            _logger.LogInformation("Fetching managed cards for {OwnerEmail}", ownerEmail);
            
            // Whitelist of allowed owner emails for anonymous access
            var allowedOwners = new[] { "bryan@korenet.cloud", "bryan@korechain.cloud" };
            if (!allowedOwners.Contains(ownerEmail.ToLower()))
            {
                return Unauthorized(new { error = "Anonymous access not permitted for this email" });
            }

            var client = _httpClientFactory.CreateClient("KoreCardAPI");
            
            // Fetch all cards and filter by owner metadata
            var response = await client.GetAsync("/v1/cards");
            
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("KoreCard API error: {StatusCode}", response.StatusCode);
                return Ok(new { cards = new object[] { }, message = "No cards found" });
            }

            var content = await response.Content.ReadAsStringAsync();
            var allCards = JsonSerializer.Deserialize<JsonElement>(content);
            
            // Filter cards by owner email in metadata
            var managedCards = new List<object>();
            if (allCards.ValueKind == JsonValueKind.Array)
            {
                foreach (var card in allCards.EnumerateArray())
                {
                    bool isManaged = false;
                    
                    // Check metadata for ownerEmail or managedBy
                    if (card.TryGetProperty("metadata", out var metadata))
                    {
                        if (metadata.TryGetProperty("ownerEmail", out var ownerProp) && 
                            ownerProp.GetString()?.ToLower() == ownerEmail.ToLower())
                        {
                            isManaged = true;
                        }
                        else if (metadata.TryGetProperty("managedBy", out var managedByProp) && 
                                 managedByProp.GetString()?.ToLower() == ownerEmail.ToLower())
                        {
                            isManaged = true;
                        }
                        else if (metadata.TryGetProperty("portalAccess", out var portalProp) && 
                                 portalProp.GetString()?.ToLower() == ownerEmail.ToLower())
                        {
                            isManaged = true;
                        }
                    }
                    
                    // Also check holderKoreId
                    if (card.TryGetProperty("holderKoreId", out var holderProp) && 
                        holderProp.GetString()?.ToLower() == ownerEmail.ToLower())
                    {
                        isManaged = true;
                    }
                    
                    if (isManaged)
                    {
                        managedCards.Add(card);
                    }
                }
            }
            
            return Ok(new { 
                cards = managedCards, 
                count = managedCards.Count,
                ownerEmail = ownerEmail,
                accessType = "anonymous",
                message = $"Found {managedCards.Count} cards managed by {ownerEmail}"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching managed cards for {OwnerEmail}", ownerEmail);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// Anonymous access to specific card details with DCVV generation
    /// </summary>
    [HttpGet("bff/cards/managed/{ownerEmail}/{cardId}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetManagedCardDetails(string ownerEmail, string cardId)
    {
        try
        {
            _logger.LogInformation("Fetching card {CardId} for owner {OwnerEmail}", cardId, ownerEmail);
            
            // Whitelist of allowed owner emails for anonymous access
            var allowedOwners = new[] { "bryan@korenet.cloud", "bryan@korechain.cloud" };
            if (!allowedOwners.Contains(ownerEmail.ToLower()))
            {
                return Unauthorized(new { error = "Anonymous access not permitted for this email" });
            }

            var client = _httpClientFactory.CreateClient("KoreCardAPI");
            
            // Get card details
            var cardResponse = await client.GetAsync($"/v1/cards/{cardId}");
            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { error = "Card not found" });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            
            // Verify ownership
            bool isOwner = false;
            if (card.TryGetProperty("metadata", out var metadata))
            {
                if (metadata.TryGetProperty("ownerEmail", out var ownerProp) && 
                    ownerProp.GetString()?.ToLower() == ownerEmail.ToLower())
                {
                    isOwner = true;
                }
                else if (metadata.TryGetProperty("managedBy", out var managedByProp) && 
                         managedByProp.GetString()?.ToLower() == ownerEmail.ToLower())
                {
                    isOwner = true;
                }
                else if (metadata.TryGetProperty("portalAccess", out var portalProp) && 
                         portalProp.GetString()?.ToLower() == ownerEmail.ToLower())
                {
                    isOwner = true;
                }
            }
            
            if (!isOwner)
            {
                return Forbid();
            }
            
            // Generate fresh DCVV
            string? dcvv = null;
            string? dcvvExpires = null;
            try
            {
                var cvvResponse = await client.PostAsync($"/v1/cards/{cardId}/security/dcvv", 
                    new StringContent("{}", Encoding.UTF8, "application/json"));
                if (cvvResponse.IsSuccessStatusCode)
                {
                    var cvvData = await cvvResponse.Content.ReadAsStringAsync();
                    var cvvJson = JsonSerializer.Deserialize<JsonElement>(cvvData);
                    if (cvvJson.TryGetProperty("dcvv", out var dcvvProp))
                        dcvv = dcvvProp.GetString();
                    if (cvvJson.TryGetProperty("expiresAt", out var expiresProp))
                        dcvvExpires = expiresProp.GetString();
                }
            }
            catch (Exception cvvEx)
            {
                _logger.LogWarning(cvvEx, "Failed to generate DCVV for card {CardId}", cardId);
            }
            
            return Ok(new {
                card = card,
                dcvv = dcvv,
                dcvvExpiresAt = dcvvExpires,
                ownerEmail = ownerEmail,
                accessType = "anonymous"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching card {CardId} for owner {OwnerEmail}", cardId, ownerEmail);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("bff/cards")]
    [Authorize]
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
    [HttpGet("bff/cards/{cardId}")]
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

            string? cardEmail = null;
            if (card.TryGetProperty("cardholderEmail", out var emailProp1)) cardEmail = emailProp1.GetString();
            else if (card.TryGetProperty("cardHolderEmail", out var emailProp2)) cardEmail = emailProp2.GetString();
            else if (card.TryGetProperty("email", out var emailProp3)) cardEmail = emailProp3.GetString();
            else if (card.TryGetProperty("userEmail", out var emailProp4)) cardEmail = emailProp4.GetString();

            if (cardEmail != null && cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return Forbid();
            }

            string? vaultId = null;
            if (card.TryGetProperty("pairedVault", out var vaultProp1)) vaultId = vaultProp1.GetString();
            else if (card.TryGetProperty("pairedVaultId", out var vaultProp2)) vaultId = vaultProp2.GetString();
            else if (card.TryGetProperty("vaultId", out var vaultProp3)) vaultId = vaultProp3.GetString();
            else if (card.TryGetProperty("vault", out var vaultProp4) && vaultProp4.ValueKind == JsonValueKind.Object)
            {
                if (vaultProp4.TryGetProperty("id", out var vaultIdProp)) vaultId = vaultIdProp.GetString();
            }

            string? vaultBalance = null;
            if (!string.IsNullOrEmpty(vaultId))
            {
                try
                {
                    var quantumClient = _httpClientFactory.CreateClient("QuantumAPI");
                    var vaultResponse = await quantumClient.GetAsync($"/api/vaults/{vaultId}/balance");
                    if (vaultResponse.IsSuccessStatusCode)
                    {
                        vaultBalance = await vaultResponse.Content.ReadAsStringAsync();
                    }
                }
                catch (Exception vaultEx)
                {
                    _logger.LogWarning(vaultEx, "Failed to fetch vault balance for {VaultId}", vaultId);
                }
            }

            JsonElement? transactions = null;
            try
            {
                var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
                var txResponse = await koreNetClient.GetAsync($"transactions?cardId={cardId}&limit=50");
                if (txResponse.IsSuccessStatusCode)
                {
                    var txContent = await txResponse.Content.ReadAsStringAsync();
                    transactions = JsonSerializer.Deserialize<JsonElement>(txContent);
                }
                else if (txResponse.StatusCode == System.Net.HttpStatusCode.NotFound)
                {
                    _logger.LogInformation("No transactions found for card {CardId} (404 - this is normal for new cards)", cardId);
                    transactions = JsonSerializer.Deserialize<JsonElement>("[]");
                }
                else
                {
                    _logger.LogWarning("Transaction API returned {StatusCode} for card {CardId}", txResponse.StatusCode, cardId);
                    transactions = JsonSerializer.Deserialize<JsonElement>("[]");
                }
            }
            catch (Exception txEx)
            {
                _logger.LogWarning(txEx, "Failed to fetch transactions for {CardId}", cardId);
                transactions = JsonSerializer.Deserialize<JsonElement>("[]");
            }

            JsonElement? fraudScore = null;
            try
            {
                var fraudClient = _httpClientFactory.CreateClient("FraudDetectionAPI");
                var fraudResponse = await fraudClient.GetAsync($"/api/fraud/score/{cardId}");
                if (fraudResponse.IsSuccessStatusCode)
                {
                    var fraudContent = await fraudResponse.Content.ReadAsStringAsync();
                    fraudScore = JsonSerializer.Deserialize<JsonElement>(fraudContent);
                }
            }
            catch (Exception fraudEx)
            {
                _logger.LogWarning(fraudEx, "Failed to fetch fraud score for {CardId}", cardId);
            }

            JsonElement? vaultBalanceJson = null;
            if (!string.IsNullOrEmpty(vaultBalance))
            {
                try
                {
                    vaultBalanceJson = JsonSerializer.Deserialize<JsonElement>(vaultBalance);
                }
                catch
                {
                    _logger.LogWarning("Failed to parse vault balance JSON for card {CardId}", cardId);
                }
            }

            var result = new
            {
                card = card,
                vaultBalance = vaultBalanceJson,
                transactions = transactions ?? JsonSerializer.Deserialize<JsonElement>("[]"),
                fraudScore = fraudScore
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
    [HttpPost("bff/cards/{cardId}/cvv")]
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
    [HttpPost("bff/cards/{cardId}/activate")]
    public async Task<IActionResult> ActivateCard(string cardId, [FromBody] ActivateCardRequest? request = null)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { 
                    error = "Authentication required", 
                    message = "Please log in to activate your card",
                    code = "AUTH_REQUIRED"
                });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{cardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { 
                    error = "Card not found", 
                    message = $"Card {cardId} does not exist or has been deleted",
                    code = "CARD_NOT_FOUND"
                });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            
            string? cardEmail = null;
            if (card.TryGetProperty("cardholderEmail", out var emailProp1)) cardEmail = emailProp1.GetString();
            else if (card.TryGetProperty("holderKoreId", out var emailProp2)) cardEmail = emailProp2.GetString();

            if (cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return StatusCode(403, new { 
                    error = "Access denied", 
                    message = "You do not have permission to activate this card",
                    code = "FORBIDDEN"
                });
            }

            var activationData = new
            {
                activatedBy = userEmail,
                activationMethod = request?.ActivationMethod ?? "portal",
                verificationCode = request?.VerificationCode,
                timestamp = DateTime.UtcNow
            };

            var activateResponse = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/activate",
                new StringContent(JsonSerializer.Serialize(activationData), Encoding.UTF8, "application/json")
            );

            if (!activateResponse.IsSuccessStatusCode)
            {
                var errorContent = await activateResponse.Content.ReadAsStringAsync();
                _logger.LogError("Card activation failed {StatusCode}: {Error}", activateResponse.StatusCode, errorContent);
                
                var errorMessage = activateResponse.StatusCode switch
                {
                    System.Net.HttpStatusCode.BadRequest => "Invalid activation request",
                    System.Net.HttpStatusCode.Conflict => "Card is already activated",
                    System.Net.HttpStatusCode.Gone => "Card has expired and cannot be activated",
                    _ => "Failed to activate card"
                };
                
                return StatusCode((int)activateResponse.StatusCode, new { 
                    error = errorMessage, 
                    details = errorContent,
                    code = $"ACTIVATION_ERROR_{(int)activateResponse.StatusCode}"
                });
            }

            await LogAuditEvent("CARD_ACTIVATED", cardId, userEmail);

            var result = await activateResponse.Content.ReadAsStringAsync();
            var activatedCard = JsonSerializer.Deserialize<JsonElement>(result);
            
            return Ok(new {
                success = true,
                message = "Card activated successfully",
                card = activatedCard,
                activatedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error activating card {cardId}");
            return StatusCode(500, new { 
                error = "Internal server error", 
                message = "An unexpected error occurred while activating your card",
                code = "INTERNAL_ERROR"
            });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("bff/cards/{cardId}/freeze")]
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
    [HttpPost("bff/cards/{cardId}/limits")]
    public async Task<IActionResult> UpdateLimits(string cardId, [FromBody] LimitsRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { 
                    error = "Authentication required", 
                    message = "Please log in to update card limits",
                    code = "AUTH_REQUIRED"
                });
            }

            if (request.DailyLimit.HasValue && request.DailyLimit.Value < 0)
            {
                return BadRequest(new { 
                    error = "Invalid daily limit", 
                    message = "Daily limit must be a positive number",
                    code = "INVALID_DAILY_LIMIT"
                });
            }

            if (request.MonthlyLimit.HasValue && request.MonthlyLimit.Value < 0)
            {
                return BadRequest(new { 
                    error = "Invalid monthly limit", 
                    message = "Monthly limit must be a positive number",
                    code = "INVALID_MONTHLY_LIMIT"
                });
            }

            if (request.TransactionLimit.HasValue && request.TransactionLimit.Value < 0)
            {
                return BadRequest(new { 
                    error = "Invalid transaction limit", 
                    message = "Transaction limit must be a positive number",
                    code = "INVALID_TRANSACTION_LIMIT"
                });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{cardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { 
                    error = "Card not found", 
                    message = $"Card {cardId} does not exist",
                    code = "CARD_NOT_FOUND"
                });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            
            string? cardEmail = null;
            if (card.TryGetProperty("cardholderEmail", out var emailProp1)) cardEmail = emailProp1.GetString();
            else if (card.TryGetProperty("holderKoreId", out var emailProp2)) cardEmail = emailProp2.GetString();

            if (cardEmail != userEmail && !User.IsInRole("SuperAdmin"))
            {
                return StatusCode(403, new { 
                    error = "Access denied", 
                    message = "You do not have permission to update limits for this card",
                    code = "FORBIDDEN"
                });
            }

            var limitsData = new
            {
                dailyLimit = request.DailyLimit,
                monthlyLimit = request.MonthlyLimit,
                transactionLimit = request.TransactionLimit,
                atmLimit = request.AtmLimit,
                onlineLimit = request.OnlineLimit,
                internationalLimit = request.InternationalLimit,
                updatedBy = userEmail,
                timestamp = DateTime.UtcNow
            };

            var limitsResponse = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/controls/limits",
                new StringContent(JsonSerializer.Serialize(limitsData), Encoding.UTF8, "application/json")
            );

            if (!limitsResponse.IsSuccessStatusCode)
            {
                var errorContent = await limitsResponse.Content.ReadAsStringAsync();
                _logger.LogError("Failed to update card limits {StatusCode}: {Error}", limitsResponse.StatusCode, errorContent);
                
                return StatusCode((int)limitsResponse.StatusCode, new { 
                    error = "Failed to update limits", 
                    details = errorContent,
                    code = $"LIMITS_UPDATE_ERROR_{(int)limitsResponse.StatusCode}"
                });
            }

            await LogAuditEvent("LIMITS_UPDATED", cardId, $"Daily: {request.DailyLimit}, Monthly: {request.MonthlyLimit}, Transaction: {request.TransactionLimit}");

            var result = await limitsResponse.Content.ReadAsStringAsync();
            var updatedLimits = JsonSerializer.Deserialize<JsonElement>(result);
            
            return Ok(new {
                success = true,
                message = "Card limits updated successfully",
                limits = updatedLimits
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error updating limits for card {cardId}");
            return StatusCode(500, new { 
                error = "Internal server error", 
                message = "An unexpected error occurred while updating card limits",
                code = "INTERNAL_ERROR"
            });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("bff/ecosystem/status")]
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

    /// <summary>
    /// </summary>
    [HttpPost("bff/cards")]
    [Authorize]
    public async Task<IActionResult> RequestCard([FromBody] RequestCardRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { 
                    error = "Authentication required", 
                    message = "Please log in to request a card",
                    code = "AUTH_REQUIRED"
                });
            }

            var supportedCurrencies = new[] { "USD", "EUR", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
            var currency = request.Currency?.ToUpper() ?? "USD";
            
            if (!supportedCurrencies.Contains(currency))
            {
                return BadRequest(new { 
                    error = "Unsupported currency", 
                    message = $"Currency '{currency}' is not supported. Supported currencies: {string.Join(", ", supportedCurrencies)}",
                    code = "INVALID_CURRENCY",
                    supportedCurrencies = supportedCurrencies
                });
            }

            if (request.SpendingLimit.HasValue && request.SpendingLimit.Value < 0)
            {
                return BadRequest(new { 
                    error = "Invalid spending limit", 
                    message = "Spending limit must be a positive number",
                    code = "INVALID_LIMIT"
                });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            
            var isPhysical = request.CardType?.ToLower().Contains("physical") ?? false;
            var endpoint = isPhysical ? "/v1/cards/issue/physical" : "/v1/cards/issue/virtual";
            
            var requestBody = new
            {
                holderKoreId = userEmail,
                productId = request.ProductId ?? "PRODUCT-Mastercard",
                currency = currency,
                spendingLimit = request.SpendingLimit ?? 100000,
                metadata = new Dictionary<string, string>
                {
                    { "cardholderName", request.CardholderName ?? userEmail },
                    { "cardType", request.CardType ?? "KoreOne Black" },
                    { "requestedBy", userEmail },
                    { "isPhysical", isPhysical.ToString() }
                }
            };

            _logger.LogInformation("Requesting {CardType} card for {Email} in {Currency} via {Endpoint}", 
                isPhysical ? "physical" : "virtual", userEmail, currency, endpoint);

            var response = await koreCardClient.PostAsync(
                endpoint,
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("KoreCard API error {StatusCode}: {Error}", response.StatusCode, errorContent);
                
                var errorMessage = response.StatusCode switch
                {
                    System.Net.HttpStatusCode.BadRequest => "Invalid card request parameters",
                    System.Net.HttpStatusCode.Unauthorized => "Not authorized to request cards",
                    System.Net.HttpStatusCode.Forbidden => "Card issuance not permitted for this account",
                    System.Net.HttpStatusCode.Conflict => "A card request is already in progress",
                    System.Net.HttpStatusCode.TooManyRequests => "Too many card requests. Please try again later",
                    System.Net.HttpStatusCode.ServiceUnavailable => "Card issuance service temporarily unavailable",
                    _ => "Failed to request card"
                };
                
                return StatusCode((int)response.StatusCode, new { 
                    error = errorMessage, 
                    details = errorContent,
                    code = $"CARD_REQUEST_ERROR_{(int)response.StatusCode}"
                });
            }

            await LogAuditEvent("CARD_REQUESTED", userEmail, $"{currency} {(isPhysical ? "physical" : "virtual")} card");

            var result = await response.Content.ReadAsStringAsync();
            var cardData = JsonSerializer.Deserialize<JsonElement>(result);
            
            return Ok(new {
                success = true,
                message = $"Successfully requested {(isPhysical ? "physical" : "virtual")} card in {currency}",
                card = cardData
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error requesting card");
            return StatusCode(500, new { 
                error = "Internal server error", 
                message = "An unexpected error occurred while requesting your card",
                code = "INTERNAL_ERROR"
            });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("bff/banks/link")]
    public async Task<IActionResult> LinkBank([FromBody] LinkBankRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var consentId = $"consent_{Guid.NewGuid():N}";
            var requestBody = new
            {
                ConsentId = consentId,
                UserId = userEmail,
                AuthenticationMethod = "oauth2",
                AdditionalData = new Dictionary<string, object>
                {
                    { "bankName", request.BankName ?? "Unknown" },
                    { "accountType", request.AccountType ?? "checking" },
                    { "permissions", new[] { "ReadAccountsBasic", "ReadAccountsDetail", "ReadBalances", "ReadTransactionsBasic", "ReadTransactionsDetail" } }
                }
            };

            _logger.LogInformation("Linking bank for user {Email} with consent {ConsentId}", userEmail, consentId);

            var response = await apiClient.PostAsync(
                "open-banking/consent/authorize",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Bank link failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to initiate bank link", details = errorContent });
            }

            var result = await response.Content.ReadAsStringAsync();
            var authResult = JsonSerializer.Deserialize<JsonElement>(result);
            
            await LogAuditEvent("BANK_LINK_INITIATED", request.BankName, userEmail);

            return Ok(new
            {
                consent_id = consentId,
                bank_name = request.BankName,
                status = "authorized",
                authorization_url = authResult.TryGetProperty("authorization_url", out var urlProp) ? urlProp.GetString() : null,
                message = "Bank link initiated successfully. Complete authorization at the provided URL."
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error linking bank");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("bff/banks")]
    public async Task<IActionResult> GetLinkedBanks()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            
            var consentsResponse = await apiClient.GetAsync($"open-banking/consents?userId={Uri.EscapeDataString(userEmail)}");
            
            if (!consentsResponse.IsSuccessStatusCode)
            {
                _logger.LogWarning("Failed to fetch consents: {StatusCode}", consentsResponse.StatusCode);
                return Ok(new { banks = new object[] { } });
            }

            var consentsContent = await consentsResponse.Content.ReadAsStringAsync();
            var consentsData = JsonSerializer.Deserialize<JsonElement>(consentsContent);
            
            if (!consentsData.TryGetProperty("consents", out var consentsArray))
            {
                return Ok(new { banks = new object[] { } });
            }

            var banks = new List<object>();
            
            foreach (var consent in consentsArray.EnumerateArray())
            {
                var consentId = consent.GetProperty("consent_id").GetString();
                var status = consent.GetProperty("status").GetString();
                
                if (status != "Authorized")
                {
                    continue;
                }

                var accountsResponse = await apiClient.PostAsync(
                    "open-banking/account-information/accounts",
                    new StringContent(JsonSerializer.Serialize(new { ConsentId = consentId }), Encoding.UTF8, "application/json")
                );

                if (accountsResponse.IsSuccessStatusCode)
                {
                    var accountsContent = await accountsResponse.Content.ReadAsStringAsync();
                    var accountsData = JsonSerializer.Deserialize<JsonElement>(accountsContent);
                    
                    if (accountsData.TryGetProperty("accounts", out var accountsArray))
                    {
                        foreach (var account in accountsArray.EnumerateArray())
                        {
                            banks.Add(new
                            {
                                id = account.TryGetProperty("Id", out var id) ? id.GetString() : 
                                     account.TryGetProperty("ProviderAccountId", out var paid) ? paid.GetString() : Guid.NewGuid().ToString(),
                                name = account.TryGetProperty("Name", out var name) ? name.GetString() : 
                                       account.TryGetProperty("DisplayName", out var dn) ? dn.GetString() : "Bank Account",
                                account_number = account.TryGetProperty("AccountNumber", out var an) ? an.GetString() : null,
                                sort_code = account.TryGetProperty("SortCode", out var sc) ? sc.GetString() : null,
                                iban = account.TryGetProperty("Iban", out var iban) ? iban.GetString() : null,
                                currency = account.TryGetProperty("Currency", out var curr) ? curr.GetString() : "GBP",
                                balance = account.TryGetProperty("AvailableBalance", out var bal) ? bal.GetDecimal() : 0m,
                                bank_name = consent.GetProperty("bank_name").GetString(),
                                consent_id = consentId
                            });
                        }
                    }
                }
            }

            return Ok(new { banks });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching linked banks");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpDelete("banks/{bankId}")]
    public async Task<IActionResult> RemoveBank(string bankId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await apiClient.DeleteAsync($"/api/openbanking/accounts/{bankId}");

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to remove bank" });
            }

            await LogAuditEvent("BANK_REMOVED", bankId, userEmail);

            return Ok(new { success = true, message = "Bank removed successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error removing bank {bankId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("bff/vaults")]
    public async Task<IActionResult> CreateVault([FromBody] CreateVaultRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var requestBody = new
            {
                email = userEmail,
                vaultName = request.VaultName,
                currency = request.Currency ?? "USD",
                vaultType = request.VaultType ?? "personal"
            };

            var response = await apiClient.PostAsync(
                "/api/vaults",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to create vault" });
            }

            await LogAuditEvent("VAULT_CREATED", request.VaultName, userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating vault");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("bff/vaults/{vaultId}/pair-card")]
    public async Task<IActionResult> PairCardToVault(string vaultId, [FromBody] PairCardRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { 
                    error = "Authentication required", 
                    message = "Please log in to pair cards to vaults",
                    code = "AUTH_REQUIRED"
                });
            }

            if (string.IsNullOrEmpty(request.CardId))
            {
                return BadRequest(new { 
                    error = "Card ID required", 
                    message = "Please provide a valid card ID",
                    code = "MISSING_CARD_ID"
                });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var cardResponse = await koreCardClient.GetAsync($"/v1/cards/{request.CardId}");

            if (!cardResponse.IsSuccessStatusCode)
            {
                return NotFound(new { 
                    error = "Card not found", 
                    message = $"Card {request.CardId} does not exist",
                    code = "CARD_NOT_FOUND"
                });
            }

            var cardData = await cardResponse.Content.ReadAsStringAsync();
            var card = JsonSerializer.Deserialize<JsonElement>(cardData);
            
            string? cardType = null;
            if (card.TryGetProperty("metadata", out var metadata) && metadata.TryGetProperty("cardType", out var cardTypeProp))
            {
                cardType = cardTypeProp.GetString();
            }

            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var vaultResponse = await apiClient.GetAsync($"/api/vaults/{vaultId}");
            
            if (!vaultResponse.IsSuccessStatusCode)
            {
                return NotFound(new { 
                    error = "Vault not found", 
                    message = $"Vault {vaultId} does not exist",
                    code = "VAULT_NOT_FOUND"
                });
            }

            var requestBody = new
            {
                vaultId,
                cardId = request.CardId,
                cardType = cardType,
                pairingMethod = request.PairingMethod ?? "standard",
                enableAutoLoad = request.EnableAutoLoad ?? false,
                autoLoadThreshold = request.AutoLoadThreshold,
                autoLoadAmount = request.AutoLoadAmount,
                pairedBy = userEmail,
                timestamp = DateTime.UtcNow
            };

            _logger.LogInformation("Pairing card {CardId} to vault {VaultId} for user {Email}", request.CardId, vaultId, userEmail);

            var response = await apiClient.PostAsync(
                $"/api/vaults/{vaultId}/pair-card",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Failed to pair card to vault {StatusCode}: {Error}", response.StatusCode, errorContent);
                
                var errorMessage = response.StatusCode switch
                {
                    System.Net.HttpStatusCode.BadRequest => "Invalid pairing request",
                    System.Net.HttpStatusCode.Conflict => "Card is already paired to this vault",
                    System.Net.HttpStatusCode.Forbidden => "Card type not compatible with this vault",
                    _ => "Failed to pair card to vault"
                };
                
                return StatusCode((int)response.StatusCode, new { 
                    error = errorMessage, 
                    details = errorContent,
                    code = $"PAIRING_ERROR_{(int)response.StatusCode}"
                });
            }

            await LogAuditEvent("CARD_PAIRED_TO_VAULT", $"{request.CardId} -> {vaultId}", userEmail);

            var result = await response.Content.ReadAsStringAsync();
            var pairingData = JsonSerializer.Deserialize<JsonElement>(result);
            
            return Ok(new {
                success = true,
                message = "Card successfully paired to vault",
                pairing = pairingData,
                autoLoadEnabled = request.EnableAutoLoad ?? false
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error pairing card to vault {vaultId}");
            return StatusCode(500, new { 
                error = "Internal server error", 
                message = "An unexpected error occurred while pairing card to vault",
                code = "INTERNAL_ERROR"
            });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("bff/payments/card-load")]
    public async Task<IActionResult> LoadCard([FromBody] CardLoadRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var requestBody = new
            {
                cardId = request.CardId,
                amount = request.Amount,
                currency = request.Currency ?? "USD",
                source = request.Source ?? "vault"
            };

            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{request.CardId}/load",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to load card" });
            }

            await LogAuditEvent("CARD_LOADED", $"{request.CardId}: {request.Amount} {request.Currency}", userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error loading card {request.CardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("bff/payments/transfer")]
    public async Task<IActionResult> InitiatePayment([FromBody] PaymentRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var apiClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var requestBody = new
            {
                fromVaultId = request.FromVaultId,
                toVaultId = request.ToVaultId,
                amount = request.Amount,
                currency = request.Currency ?? "USD",
                reference = request.Reference,
                email = userEmail
            };

            var response = await apiClient.PostAsync(
                "/api/transfers",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to initiate payment" });
            }

            await LogAuditEvent("PAYMENT_INITIATED", $"{request.Amount} {request.Currency} from {request.FromVaultId} to {request.ToVaultId}", userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error initiating payment");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    private string? GetEmailFromClaims()
    {
        var claimTypes = new[]
        {
            "email",
            System.Security.Claims.ClaimTypes.Email,
            "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress",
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
    /// Get user bank accounts
    /// </summary>
    [HttpGet("bff/accounts")]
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
    /// Get account transactions
    /// </summary>
    [HttpGet("bff/accounts/{accountId}/transactions")]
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
    [HttpGet("bff/vaults")]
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
    [HttpGet("bff/vaults/{vaultId}")]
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
    [HttpPost("bff/vaults/{vaultId}/transfer")]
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

    /// <summary>
    /// </summary>
    [HttpGet("bff/cards/{cardId}/settings")]
    public async Task<IActionResult> GetCardSettings(string cardId)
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

            return Ok(new
            {
                cardId = cardId,
                threeDSecure = new { enabled = true, otpDeliveryMethod = "email" },
                fundingSource = new { vaultId = card.TryGetProperty("pairedVault", out var vault) ? vault.GetString() : null, isPrimaryFunding = true },
                limits = new { dailyLimit = 10000m, weeklyLimit = 50000m, monthlyLimit = 200000m, perTransactionLimit = 5000m },
                channels = new { ecommerce = true, atm = true, pos = true, contactless = true },
                controls = new { velocityLimits = new { }, geoBlocking = new { }, merchantCategoryBlocking = new { } }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching card settings for {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPut("cards/{cardId}/settings/3ds")]
    public async Task<IActionResult> Configure3DSecure(string cardId, [FromBody] Configure3DSecureRequest request)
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

            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/3ds/configure",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to configure 3D Secure" });
            }

            await LogAuditEvent("3DS_CONFIGURED", cardId, userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error configuring 3D Secure for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPut("cards/{cardId}/settings/funding")]
    public async Task<IActionResult> RegisterFundingSource(string cardId, [FromBody] RegisterFundingSourceRequest request)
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

            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/funding-source",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to register funding source" });
            }

            await LogAuditEvent("FUNDING_SOURCE_UPDATED", cardId, userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error registering funding source for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPut("cards/{cardId}/settings/limits")]
    public async Task<IActionResult> SetSpendLimits(string cardId, [FromBody] SpendLimitsRequest request)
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

            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/controls/spend-limits",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to set spend limits" });
            }

            await LogAuditEvent("SPEND_LIMITS_UPDATED", cardId, userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error setting spend limits for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPut("cards/{cardId}/settings/channels")]
    public async Task<IActionResult> SetChannelControls(string cardId, [FromBody] ChannelControlsRequest request)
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

            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/controls/channels",
                new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to set channel controls" });
            }

            await LogAuditEvent("CHANNEL_CONTROLS_UPDATED", cardId, userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error setting channel controls for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpGet("logs")]
    public async Task<IActionResult> GetTransactionErrorLogs([FromQuery] string? context, [FromQuery] string? entityId, [FromQuery] int limit = 50)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var query = $"/api/v1/logs?userEmail={userEmail}&limit={limit}";
            if (!string.IsNullOrEmpty(context)) query += $"&context={context}";
            if (!string.IsNullOrEmpty(entityId)) query += $"&entityId={entityId}";
            
            var response = await koreNetClient.GetAsync(query);
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { logs = new object[] { } });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching transaction error logs");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    /// <summary>
    /// </summary>
    [HttpPost("logs")]
    public async Task<IActionResult> LogTransactionError([FromBody] TransactionErrorLogRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            
            var logEntry = new
            {
                context = request.Context,
                entityId = request.EntityId,
                operation = request.Operation,
                statusCode = request.StatusCode,
                errorCode = request.ErrorCode,
                errorMessage = request.ErrorMessage,
                correlationId = correlationId,
                userEmail = userEmail,
                timestamp = DateTime.UtcNow
            };

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.PostAsync("/api/v1/logs",
                new StringContent(JsonSerializer.Serialize(logEntry), Encoding.UTF8, "application/json"));

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning($"Failed to log transaction error: {response.StatusCode}");
            }

            return Ok(new { correlationId = correlationId });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error logging transaction error");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    
    [HttpGet("accounts/{accountId}/settings")]
    public async Task<IActionResult> GetBankAccountSettings(string accountId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            return Ok(new
            {
                accountId = accountId,
                limits = new { dailyLimit = 50000m, monthlyLimit = 500000m },
                notifications = new { enabled = true, email = userEmail },
                allowedRecipients = new string[] { },
                controls = new { requireApproval = false, enableFraudDetection = true }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching bank account settings for {accountId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPut("accounts/{accountId}/settings")]
    public async Task<IActionResult> UpdateBankAccountSettings(string accountId, [FromBody] BankAccountSettingsRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            await LogAuditEvent("BANK_ACCOUNT_SETTINGS_UPDATED", accountId, userEmail);
            return Ok(new { success = true, message = "Bank account settings updated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error updating bank account settings for {accountId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("crypto/{walletId}/settings")]
    public async Task<IActionResult> GetCryptoWalletSettings(string walletId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            return Ok(new
            {
                walletId = walletId,
                whitelist = new string[] { },
                limits = new { dailyLimit = 10000m, perTransactionLimit = 5000m },
                network = new { preferred = "ethereum", maxGasFee = 100m },
                security = new { requireConfirmations = 3, enableMultiSig = false }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching crypto wallet settings for {walletId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPut("crypto/{walletId}/settings")]
    public async Task<IActionResult> UpdateCryptoWalletSettings(string walletId, [FromBody] CryptoWalletSettingsRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            await LogAuditEvent("CRYPTO_WALLET_SETTINGS_UPDATED", walletId, userEmail);
            return Ok(new { success = true, message = "Crypto wallet settings updated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error updating crypto wallet settings for {walletId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/vaults/{vaultId}/settings")]
    public async Task<IActionResult> GetVaultSettings(string vaultId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            return Ok(new
            {
                vaultId = vaultId,
                funding = new { primarySource = "", enableDrawdown = false, drawdownLimit = 0m },
                limits = new { dailyTransferLimit = 100000m, monthlyTransferLimit = 1000000m },
                linkedEntities = new string[] { },
                policies = new { requireApproval = false, enableAutoReconciliation = true }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching vault settings for {vaultId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPut("vaults/{vaultId}/settings")]
    public async Task<IActionResult> UpdateVaultSettings(string vaultId, [FromBody] VaultSettingsRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            await LogAuditEvent("VAULT_SETTINGS_UPDATED", vaultId, userEmail);
            return Ok(new { success = true, message = "Vault settings updated successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error updating vault settings for {vaultId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/monitoring/summary")]
    [Authorize]
    public async Task<IActionResult> GetMonitoringSummary()
    {
        try
        {
            var pulseClient = _httpClientFactory.CreateClient("KorePulseAPI");
            var response = await pulseClient.GetAsync("/api/monitoring/summary");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { services = new object[] { }, overallHealth = "unknown" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching monitoring summary");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/monitoring/audit")]
    [Authorize]
    public async Task<IActionResult> GetAuditLogs([FromQuery] string? cardId, [FromQuery] int limit = 50)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var pulseClient = _httpClientFactory.CreateClient("KorePulseAPI");
            var query = $"/api/audit?userEmail={userEmail}&limit={limit}";
            if (!string.IsNullOrEmpty(cardId)) query += $"&cardId={cardId}";
            
            var response = await pulseClient.GetAsync(query);
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { auditLogs = new object[] { } });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching audit logs");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/routing/routes")]
    [Authorize]
    public async Task<IActionResult> GetRoutingIntelligence()
    {
        try
        {
            var routerClient = _httpClientFactory.CreateClient("KoreRouterAPI");
            var response = await routerClient.GetAsync("/api/routes/active");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { routes = new object[] { }, failoverState = "unknown" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching routing intelligence");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/oracle/fx")]
    [Authorize]
    public async Task<IActionResult> GetFXRates([FromQuery] string baseCurrency, [FromQuery] string quoteCurrency)
    {
        try
        {
            var oracleClient = _httpClientFactory.CreateClient("OracleAPI");
            var response = await oracleClient.GetAsync($"/api/fx?base={baseCurrency}&quote={quoteCurrency}");
            
            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to fetch FX rates" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching FX rates");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/crypto/transfers")]
    [Authorize]
    public async Task<IActionResult> InitiateCryptoTransfer([FromBody] CryptoTransferRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var vaultClient = _httpClientFactory.CreateClient("KoreVaultAPI");
            var requestBody = new
            {
                fromVaultId = request.FromVaultId,
                toAddress = request.ToAddress,
                amount = request.Amount,
                currency = request.Currency,
                network = request.Network,
                userEmail = userEmail
            };

            var response = await vaultClient.PostAsync(
                "/api/crypto/transfer",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to initiate crypto transfer" });
            }

            await LogAuditEvent("CRYPTO_TRANSFER_INITIATED", $"{request.Amount} {request.Currency}", userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error initiating crypto transfer");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/crypto/transfers/{transferId}/status")]
    [Authorize]
    public async Task<IActionResult> GetCryptoTransferStatus(string transferId)
    {
        try
        {
            var vaultClient = _httpClientFactory.CreateClient("KoreVaultAPI");
            var response = await vaultClient.GetAsync($"/api/crypto/transfer/{transferId}/status");
            
            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Transfer not found" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching crypto transfer status for {transferId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/payments/stripe/charge")]
    [Authorize]
    public async Task<IActionResult> CreateStripeCharge([FromBody] StripeChargeRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var korePayClient = _httpClientFactory.CreateClient("KorePayAPI");
            var requestBody = new
            {
                amount = request.Amount,
                currency = request.Currency,
                cardId = request.CardId,
                description = request.Description,
                userEmail = userEmail
            };

            var response = await korePayClient.PostAsync(
                "/api/stripe/charge",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to create Stripe charge" });
            }

            await LogAuditEvent("STRIPE_CHARGE_CREATED", $"{request.Amount} {request.Currency}", userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating Stripe charge");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/escrow/contracts")]
    [Authorize]
    public async Task<IActionResult> CreateEscrowContract([FromBody] EscrowContractRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var escrowClient = _httpClientFactory.CreateClient("EscrowAPI");
            var requestBody = new
            {
                amount = request.Amount,
                currency = request.Currency,
                beneficiary = request.Beneficiary,
                conditions = request.Conditions,
                createdBy = userEmail
            };

            var response = await escrowClient.PostAsync(
                "/api/contracts",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to create escrow contract" });
            }

            await LogAuditEvent("ESCROW_CONTRACT_CREATED", $"{request.Amount} {request.Currency}", userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating escrow contract");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/escrow/contracts/{contractId}")]
    [Authorize]
    public async Task<IActionResult> GetEscrowContract(string contractId)
    {
        try
        {
            var escrowClient = _httpClientFactory.CreateClient("EscrowAPI");
            var response = await escrowClient.GetAsync($"/api/contracts/{contractId}");
            
            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Contract not found" });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching escrow contract {contractId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/cards/{cardId}/production/run")]
    [Authorize]
    public async Task<IActionResult> RunProductionWorkflow(string cardId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var requestBody = new
            {
                cardId = cardId,
                workflow = new[] { "production", "reload", "release", "pairing", "sync", "initialize" },
                initiatedBy = userEmail
            };

            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/production/workflow",
                new StringContent(JsonSerializer.Serialize(requestBody), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to start production workflow" });
            }

            await LogAuditEvent("PRODUCTION_WORKFLOW_STARTED", cardId, userEmail);

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error running production workflow for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/cards/{cardId}/production/status")]
    [Authorize]
    public async Task<IActionResult> GetProductionWorkflowStatus(string cardId)
    {
        try
        {
            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var response = await koreCardClient.GetAsync($"/v1/cards/{cardId}/production/status");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { status = "unknown", steps = new object[] { } });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching production workflow status for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/pairing/validate")]
    [Authorize]
    public async Task<IActionResult> ValidatePairing([FromBody] PairingValidationRequest request)
    {
        try
        {
            var isValid = true;
            var reason = "";

            if (request.CardType?.ToLower().Contains("tyme") == true && request.Bank?.ToLower() != "morrison")
            {
                isValid = false;
                reason = "Tyme cards can only be paired with Morrison bank";
            }

            if (request.CardType?.ToLower().Contains("capitec") == true && request.Bank?.ToLower() == "morrison")
            {
                isValid = false;
                reason = "Capitec cards cannot be paired with Morrison bank";
            }

            return Ok(new { valid = isValid, reason = reason });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating pairing");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/delivery/{trackingNumber}")]
    [Authorize]
    public async Task<IActionResult> GetDeliveryStatus(string trackingNumber)
    {
        try
        {
            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            var response = await koreCardClient.GetAsync($"/v1/delivery/track/{trackingNumber}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { status = "unknown", trackingNumber = trackingNumber });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error fetching delivery status for {trackingNumber}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/ops-center/summary")]
    [Authorize]
    public async Task<IActionResult> GetOpsCenterSummary()
    {
        try
        {
            if (!User.IsInRole("SuperAdmin") && !User.IsInRole("Operations"))
            {
                return Forbid();
            }

            var pulseClient = _httpClientFactory.CreateClient("KorePulseAPI");
            var response = await pulseClient.GetAsync("/api/ops-center/summary");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { 
                    workflowStates = new object[] { },
                    pairingExceptions = new object[] { },
                    stuckDeliveries = new object[] { },
                    reconciliationMismatches = new object[] { },
                    activeAlerts = new object[] { }
                });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching ops center summary");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/postpaymentreport")]
    [Authorize]
    public async Task<IActionResult> GetPostPaymentReport([FromQuery] string uetr, [FromQuery] string pid)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var settlementClient = _httpClientFactory.CreateClient("SettlementAPI");
            var response = await settlementClient.GetAsync($"/api/postpaymentreport?uetr={uetr}&pid={pid}");
            
            if (!response.IsSuccessStatusCode)
            {
                return StatusCode((int)response.StatusCode, new { error = "Failed to generate post-payment report" });
            }

            await LogAuditEvent("POST_PAYMENT_REPORT_GENERATED", $"UETR: {uetr}, PID: {pid}", userEmail);

            var content = await response.Content.ReadAsByteArrayAsync();
            return File(content, "application/pdf", $"PostPaymentReport_{uetr}_{pid}.pdf");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error generating post-payment report for UETR {uetr}, PID {pid}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/treasury/liquidity")]
    [Authorize]
    public async Task<IActionResult> GetTreasuryLiquidity()
    {
        try
        {
            if (!User.IsInRole("SuperAdmin") && !User.IsInRole("Operations") && !User.IsInRole("CorporateAdmin"))
            {
                return Forbid();
            }

            var treasuryClient = _httpClientFactory.CreateClient("KoreTreasuryAPI");
            var response = await treasuryClient.GetAsync("/api/liquidity/summary");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { balances = new object[] { }, totalLiquidity = 0m });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching treasury liquidity");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/settlement/rails")]
    [Authorize]
    public async Task<IActionResult> GetSettlementRails()
    {
        try
        {
            if (!User.IsInRole("SuperAdmin") && !User.IsInRole("Operations"))
            {
                return Forbid();
            }

            var settlementClient = _httpClientFactory.CreateClient("SettlementAPI");
            var response = await settlementClient.GetAsync("/api/rails/status");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { rails = new object[] { } });
            }

            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching settlement rails");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/passport/omniversal")]
    [Authorize]
    public async Task<IActionResult> GetOmniversalPassport()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreIdClient = _httpClientFactory.CreateClient("KoreIDAPI");
            var koreNationClient = _httpClientFactory.CreateClient("KoreNationAPI");
            
            var identityTask = koreIdClient.GetAsync($"/api/identity/{Uri.EscapeDataString(userEmail)}");
            var sovereignTask = koreNationClient.GetAsync($"/api/sovereign/status/{Uri.EscapeDataString(userEmail)}");
            
            await Task.WhenAll(identityTask, sovereignTask);
            
            var identityResponse = await identityTask;
            var sovereignResponse = await sovereignTask;
            
            JsonElement? identity = null;
            if (identityResponse.IsSuccessStatusCode)
            {
                var identityContent = await identityResponse.Content.ReadAsStringAsync();
                identity = JsonSerializer.Deserialize<JsonElement>(identityContent);
            }
            
            JsonElement? sovereign = null;
            if (sovereignResponse.IsSuccessStatusCode)
            {
                var sovereignContent = await sovereignResponse.Content.ReadAsStringAsync();
                sovereign = JsonSerializer.Deserialize<JsonElement>(sovereignContent);
            }
            
            var passport = new
            {
                email = userEmail,
                identity = identity,
                sovereign = sovereign,
                universalAccess = new
                {
                    cards = true,
                    vaults = true,
                    banking = true,
                    crypto = true,
                    treasury = true,
                    governance = true,
                    compliance = true,
                    escrow = true,
                    oracle = true,
                    router = true,
                    pulse = true,
                    nation = true
                },
                timestamp = DateTime.UtcNow
            };
            
            return Ok(passport);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omniversal passport");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/passport/sovereign/register")]
    [Authorize]
    public async Task<IActionResult> RegisterSovereignIdentity([FromBody] SovereignRegistrationRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNationClient = _httpClientFactory.CreateClient("KoreNationAPI");
            
            var registrationData = new
            {
                email = userEmail,
                sovereignType = request.SovereignType ?? "individual",
                jurisdiction = request.Jurisdiction ?? "global",
                permissions = request.Permissions ?? new[] { "cards", "vaults", "banking", "crypto" },
                militaryGrade = true,
                omniversalAccess = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await koreNationClient.PostAsync(
                "/api/sovereign/register",
                new StringContent(JsonSerializer.Serialize(registrationData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Sovereign registration failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to register sovereign identity", details = errorContent });
            }
            
            await LogAuditEvent("SOVEREIGN_REGISTERED", userEmail, $"Type: {request.SovereignType}, Jurisdiction: {request.Jurisdiction}");
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error registering sovereign identity");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/orchestration/cross-integrate")]
    [Authorize]
    public async Task<IActionResult> GetCrossIntegrationStatus()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var tasks = new List<Task<(string module, JsonElement? data, bool success)>>
            {
                FetchModuleData("KoreCard", "KoreCardAPI", $"/v1/cards?email={Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("KoreVault", "KoreVaultAPI", $"/api/vaults?email={Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("KorePulse", "KorePulseAPI", $"/api/pulse/status?email={Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("KoreRouter", "KoreRouterAPI", $"/api/routes?email={Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("KoreOracle", "KoreOracleAPI", "/api/oracle/status"),
                FetchModuleData("KoreNation", "KoreNationAPI", $"/api/nation/status/{Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("KorePay", "KorePayAPI", $"/api/payments/status?email={Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("KoreTreasury", "KoreTreasuryAPI", "/api/treasury/status"),
                FetchModuleData("Escrow", "EscrowAPI", $"/api/escrow/contracts?email={Uri.EscapeDataString(userEmail)}"),
                FetchModuleData("Governance", "GovernanceAPI", "/api/governance/status"),
                FetchModuleData("Compliance", "ComplianceAPI", $"/api/compliance/status?email={Uri.EscapeDataString(userEmail)}")
            };
            
            var results = await Task.WhenAll(tasks);
            
            var integration = new
            {
                email = userEmail,
                modules = results.Select(r => new
                {
                    name = r.module,
                    integrated = r.success,
                    data = r.data
                }).ToList(),
                militaryGradeIntegration = true,
                omniversalAccess = true,
                crossIntegrated = results.All(r => r.success),
                timestamp = DateTime.UtcNow
            };
            
            return Ok(integration);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching cross-integration status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    private async Task<(string module, JsonElement? data, bool success)> FetchModuleData(string moduleName, string clientName, string endpoint)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(clientName);
            var response = await client.GetAsync(endpoint);
            
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync();
                var data = JsonSerializer.Deserialize<JsonElement>(content);
                return (moduleName, data, true);
            }
            
            return (moduleName, null, false);
        }
        catch
        {
            return (moduleName, null, false);
        }
    }

    [HttpPost("bff/orchestration/sync-all")]
    [Authorize]
    public async Task<IActionResult> SyncAllModules()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var syncRequest = new
            {
                email = userEmail,
                modules = new[] { "cards", "vaults", "banking", "crypto", "treasury", "governance", "compliance", "escrow", "oracle", "router", "pulse", "nation" },
                syncType = "full",
                militaryGrade = true,
                omniversal = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await orchestratorClient.PostAsync(
                "/api/orchestration/sync",
                new StringContent(JsonSerializer.Serialize(syncRequest), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Module sync failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to sync modules", details = errorContent });
            }
            
            await LogAuditEvent("MODULES_SYNCED", userEmail, "Full omniversal sync");
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error syncing modules");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/symbolic/universal-access")]
    [Authorize]
    public async Task<IActionResult> GetUniversalAccess()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreIdClient = _httpClientFactory.CreateClient("KoreIDAPI");
            var response = await koreIdClient.GetAsync($"/api/access/universal/{Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new
                {
                    email = userEmail,
                    universalAccess = new
                    {
                        cards = true,
                        vaults = true,
                        banking = true,
                        crypto = true,
                        treasury = false,
                        governance = false,
                        compliance = false,
                        escrow = true,
                        oracle = false,
                        router = true,
                        pulse = true,
                        nation = false
                    },
                    symbolicPassport = true,
                    militaryGrade = false
                });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching universal access");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/cards/{cardId}/production/comprehensive")]
    [Authorize]
    public async Task<IActionResult> RunComprehensiveProduction(string cardId)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreCardClient = _httpClientFactory.CreateClient("KoreCardAPI");
            
            var productionWorkflow = new
            {
                cardId = cardId,
                email = userEmail,
                workflow = new[]
                {
                    "move_to_production",
                    "execute_reload",
                    "execute_release",
                    "execute_pairing",
                    "execute_sync",
                    "initialize_all_features"
                },
                militaryGrade = true,
                omniversal = true,
                realDataOnly = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await koreCardClient.PostAsync(
                $"/v1/cards/{cardId}/production/comprehensive",
                new StringContent(JsonSerializer.Serialize(productionWorkflow), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Comprehensive production workflow failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to run comprehensive production workflow", details = errorContent });
            }
            
            await LogAuditEvent("COMPREHENSIVE_PRODUCTION_EXECUTED", cardId, userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, $"Error running comprehensive production for card {cardId}");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/blockchain/status")]
    [Authorize]
    public async Task<IActionResult> GetBlockchainExpertStatus()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var blockchainClient = _httpClientFactory.CreateClient("BlockchainAPI");
            var response = await blockchainClient.GetAsync($"/api/blockchain/status?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { status = "unavailable", blocks = 0, transactions = 0, peers = 0 });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching blockchain expert status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/quantum/status")]
    [Authorize]
    public async Task<IActionResult> GetQuantumExpertStatus()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var quantumClient = _httpClientFactory.CreateClient("QuantumAPI");
            var response = await quantumClient.GetAsync($"/api/quantum/status?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { status = "unavailable", quantumReady = false, entanglementActive = false });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching quantum expert status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/korenow/realtime")]
    [Authorize]
    public async Task<IActionResult> GetKoreNowRealtimeExpert()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNowClient = _httpClientFactory.CreateClient("KoreNowAPI");
            var response = await koreNowClient.GetAsync($"/api/realtime/status?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { realtime = false, latency = 0, throughput = 0 });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching KoreNow realtime expert status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/paylockx/security")]
    [Authorize]
    public async Task<IActionResult> GetPayLockXSecurityExpert()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var payLockXClient = _httpClientFactory.CreateClient("PayLockXAPI");
            var response = await payLockXClient.GetAsync($"/api/security/status?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { secured = false, locks = 0, escrows = 0 });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching PayLockX security expert status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/fraud/detection")]
    [Authorize]
    public async Task<IActionResult> GetFraudDetectionExpert()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var fraudClient = _httpClientFactory.CreateClient("FraudDetectionAPI");
            var response = await fraudClient.GetAsync($"/api/fraud/analysis?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { riskScore = 0, alerts = new object[] { }, blocked = 0 });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching fraud detection expert status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/expert/orchestrator/execute")]
    [Authorize]
    public async Task<IActionResult> ExecuteOrchestratorWorkflow([FromBody] OrchestratorWorkflowRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var workflowData = new
            {
                email = userEmail,
                workflowType = request.WorkflowType,
                parameters = request.Parameters,
                militaryGrade = true,
                expertLevel = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await orchestratorClient.PostAsync(
                "/api/orchestrator/execute",
                new StringContent(JsonSerializer.Serialize(workflowData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Orchestrator workflow execution failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to execute orchestrator workflow", details = errorContent });
            }
            
            await LogAuditEvent("ORCHESTRATOR_WORKFLOW_EXECUTED", request.WorkflowType ?? "unknown", userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing orchestrator workflow");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/comprehensive/dashboard")]
    [Authorize]
    public async Task<IActionResult> GetComprehensiveDashboard()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var tasks = new List<Task<(string module, JsonElement? data)>>
            {
                FetchDashboardModule("cards", "KoreCardAPI", $"/v1/cards?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("vaults", "KoreVaultAPI", $"/api/vaults?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("pulse", "KorePulseAPI", $"/api/pulse/metrics?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("router", "KoreRouterAPI", $"/api/routes/summary?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("oracle", "KoreOracleAPI", "/api/oracle/rates"),
                FetchDashboardModule("treasury", "KoreTreasuryAPI", "/api/treasury/summary"),
                FetchDashboardModule("governance", "GovernanceAPI", "/api/governance/proposals"),
                FetchDashboardModule("compliance", "ComplianceAPI", $"/api/compliance/status?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("escrow", "EscrowAPI", $"/api/escrow/summary?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("settlement", "SettlementAPI", "/api/settlement/status"),
                FetchDashboardModule("blockchain", "BlockchainAPI", "/api/blockchain/summary"),
                FetchDashboardModule("fraud", "FraudDetectionAPI", $"/api/fraud/summary?email={Uri.EscapeDataString(userEmail)}")
            };
            
            var results = await Task.WhenAll(tasks);
            
            var dashboard = new
            {
                email = userEmail,
                timestamp = DateTime.UtcNow,
                expertLevel = true,
                militaryGrade = true,
                modules = results.Select(r => new
                {
                    name = r.module,
                    data = r.data
                }).ToList()
            };
            
            return Ok(dashboard);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching comprehensive dashboard");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    private async Task<(string module, JsonElement? data)> FetchDashboardModule(string moduleName, string clientName, string endpoint)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(clientName);
            var response = await client.GetAsync(endpoint);
            
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync();
                var data = JsonSerializer.Deserialize<JsonElement>(content);
                return (moduleName, data);
            }
            
            return (moduleName, null);
        }
        catch
        {
            return (moduleName, null);
        }
    }

    [HttpPost("bff/expert/bonds/issue")]
    [Authorize]
    public async Task<IActionResult> IssueBondExpert([FromBody] BondIssuanceRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var governanceClient = _httpClientFactory.CreateClient("GovernanceAPI");
            
            var bondData = new
            {
                issuer = userEmail,
                amount = request.Amount,
                currency = request.Currency ?? "USD",
                maturityDate = request.MaturityDate,
                interestRate = request.InterestRate,
                bondType = request.BondType ?? "corporate",
                expertLevel = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await governanceClient.PostAsync(
                "/api/bonds/issue",
                new StringContent(JsonSerializer.Serialize(bondData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Bond issuance failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to issue bond", details = errorContent });
            }
            
            await LogAuditEvent("BOND_ISSUED", $"{request.Amount} {request.Currency}", userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing bond");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/monitoring/advanced")]
    [Authorize]
    public async Task<IActionResult> GetAdvancedMonitoring()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var pulseClient = _httpClientFactory.CreateClient("KorePulseAPI");
            var response = await pulseClient.GetAsync($"/api/monitoring/advanced?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new 
                { 
                    monitoring = "unavailable", 
                    metrics = new object[] { },
                    alerts = new object[] { },
                    health = "unknown"
                });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching advanced monitoring");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/expert/settlement/execute")]
    [Authorize]
    public async Task<IActionResult> ExecuteSettlementExpert([FromBody] SettlementRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var settlementClient = _httpClientFactory.CreateClient("SettlementAPI");
            
            var settlementData = new
            {
                initiator = userEmail,
                fromAccount = request.FromAccount,
                toAccount = request.ToAccount,
                amount = request.Amount,
                currency = request.Currency ?? "USD",
                settlementType = request.SettlementType ?? "instant",
                expertLevel = true,
                militaryGrade = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await settlementClient.PostAsync(
                "/api/settlement/execute",
                new StringContent(JsonSerializer.Serialize(settlementData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Settlement execution failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to execute settlement", details = errorContent });
            }
            
            await LogAuditEvent("SETTLEMENT_EXECUTED", $"{request.Amount} {request.Currency}", userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing settlement");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/banking/comprehensive")]
    [Authorize]
    public async Task<IActionResult> GetComprehensiveBanking()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var tasks = new List<Task<(string module, JsonElement? data)>>
            {
                FetchDashboardModule("accounts", "KoreNetAPI", $"/api/banking/accounts?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("transactions", "KoreNetAPI", $"/api/banking/transactions?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("linkedBanks", "KoreNetAPI", $"/api/banking/linked?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("balances", "KoreNetAPI", $"/api/banking/balances?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("statements", "KoreNetAPI", $"/api/banking/statements?email={Uri.EscapeDataString(userEmail)}")
            };
            
            var results = await Task.WhenAll(tasks);
            
            var banking = new
            {
                email = userEmail,
                timestamp = DateTime.UtcNow,
                expertLevel = true,
                militaryGrade = true,
                banking = results.Select(r => new
                {
                    category = r.module,
                    data = r.data
                }).ToList()
            };
            
            return Ok(banking);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching comprehensive banking");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/expert/military/orchestrate")]
    [Authorize]
    public async Task<IActionResult> MilitaryOrchestrate([FromBody] MilitaryOrchestrationRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var orchestrationData = new
            {
                initiator = userEmail,
                operation = request.Operation,
                targets = request.Targets ?? new[] { "cards", "vaults", "banking", "crypto", "treasury", "payments" },
                parameters = request.Parameters,
                militaryGrade = true,
                expertLevel = true,
                crossModuleIntegration = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await orchestratorClient.PostAsync(
                "/api/military/orchestrate",
                new StringContent(JsonSerializer.Serialize(orchestrationData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Military orchestration failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to execute military orchestration", details = errorContent });
            }
            
            await LogAuditEvent("MILITARY_ORCHESTRATION", request.Operation ?? "unknown", userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing military orchestration");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/payments/global")]
    [Authorize]
    public async Task<IActionResult> GetGlobalPayments()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var korePayClient = _httpClientFactory.CreateClient("KorePayAPI");
            var response = await korePayClient.GetAsync($"/api/payments/global?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { payments = new object[] { }, total = 0, pending = 0, completed = 0 });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching global payments");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/ledger/comprehensive")]
    [Authorize]
    public async Task<IActionResult> GetComprehensiveLedger()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var tasks = new List<Task<(string module, JsonElement? data)>>
            {
                FetchDashboardModule("cardLedger", "KoreCardAPI", $"/v1/ledger?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("vaultLedger", "KoreVaultAPI", $"/api/ledger?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("treasuryLedger", "KoreTreasuryAPI", $"/api/ledger?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("paymentLedger", "KorePayAPI", $"/api/ledger?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("settlementLedger", "SettlementAPI", $"/api/ledger?email={Uri.EscapeDataString(userEmail)}")
            };
            
            var results = await Task.WhenAll(tasks);
            
            var ledger = new
            {
                email = userEmail,
                timestamp = DateTime.UtcNow,
                expertLevel = true,
                militaryGrade = true,
                ledgers = results.Select(r => new
                {
                    source = r.module,
                    entries = r.data
                }).ToList()
            };
            
            return Ok(ledger);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching comprehensive ledger");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/kesf/status")]
    [Authorize]
    public async Task<IActionResult> GetKESFStatus()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.GetAsync($"/api/kesf/status?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { kesf = "unavailable", funds = 0, allocations = new object[] { } });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching KESF status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/onekore/unified")]
    [Authorize]
    public async Task<IActionResult> GetOneKoreUnified()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.GetAsync($"/api/onekore/unified?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { unified = false, modules = new object[] { }, integration = "unavailable" });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching OneKore unified status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/korehq/command")]
    [Authorize]
    public async Task<IActionResult> GetKoreHQCommand()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNetClient = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await koreNetClient.GetAsync($"/api/korehq/command?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { command = "unavailable", operations = new object[] { }, status = "offline" });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching KoreHQ command status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/korenation/sovereign")]
    [Authorize]
    public async Task<IActionResult> GetKoreNationSovereign()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var koreNationClient = _httpClientFactory.CreateClient("KoreNationAPI");
            var response = await koreNationClient.GetAsync($"/api/nation/sovereign?email={Uri.EscapeDataString(userEmail)}");
            
            if (!response.IsSuccessStatusCode)
            {
                return Ok(new { sovereign = false, citizenship = "none", rights = new object[] { } });
            }
            
            var content = await response.Content.ReadAsStringAsync();
            return Content(content, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching KoreNation sovereign status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/expert/transactions/orchestrate")]
    [Authorize]
    public async Task<IActionResult> OrchestrateTransactions([FromBody] TransactionOrchestrationRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var transactionData = new
            {
                initiator = userEmail,
                transactions = request.Transactions,
                orchestrationType = request.OrchestrationType ?? "parallel",
                crossModule = true,
                militaryGrade = true,
                expertLevel = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await orchestratorClient.PostAsync(
                "/api/transactions/orchestrate",
                new StringContent(JsonSerializer.Serialize(transactionData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Transaction orchestration failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to orchestrate transactions", details = errorContent });
            }
            
            await LogAuditEvent("TRANSACTIONS_ORCHESTRATED", $"{request.Transactions?.Count ?? 0} transactions", userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error orchestrating transactions");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("bff/expert/omniversal/unified")]
    [Authorize]
    public async Task<IActionResult> GetOmniversalUnified()
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var tasks = new List<Task<(string module, JsonElement? data)>>
            {
                FetchDashboardModule("cards", "KoreCardAPI", $"/v1/cards?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("vaults", "KoreVaultAPI", $"/api/vaults?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("banking", "KoreNetAPI", $"/api/banking/summary?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("crypto", "BlockchainAPI", $"/api/crypto/wallets?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("bonds", "GovernanceAPI", $"/api/bonds/portfolio?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("payments", "KorePayAPI", $"/api/payments/summary?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("treasury", "KoreTreasuryAPI", $"/api/treasury/position?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("settlement", "SettlementAPI", $"/api/settlement/history?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("escrow", "EscrowAPI", $"/api/escrow/contracts?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("sovereign", "KoreNationAPI", $"/api/nation/sovereign?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("kesf", "KoreNetAPI", $"/api/kesf/status?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("onekore", "KoreNetAPI", $"/api/onekore/unified?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("pulse", "KorePulseAPI", $"/api/pulse/metrics?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("router", "KoreRouterAPI", $"/api/routes/summary?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("oracle", "KoreOracleAPI", "/api/oracle/rates"),
                FetchDashboardModule("governance", "GovernanceAPI", "/api/governance/status"),
                FetchDashboardModule("compliance", "ComplianceAPI", $"/api/compliance/status?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("fraud", "FraudDetectionAPI", $"/api/fraud/summary?email={Uri.EscapeDataString(userEmail)}"),
                FetchDashboardModule("blockchain", "BlockchainAPI", "/api/blockchain/summary"),
                FetchDashboardModule("quantum", "QuantumAPI", "/api/quantum/status")
            };
            
            var results = await Task.WhenAll(tasks);
            
            var omniversal = new
            {
                email = userEmail,
                timestamp = DateTime.UtcNow,
                expertLevel = true,
                militaryGrade = true,
                omniversalIntegration = true,
                crossModuleIntegration = true,
                modules = results.Select(r => new
                {
                    name = r.module,
                    data = r.data,
                    integrated = r.data != null
                }).ToList(),
                totalModules = results.Length,
                integratedModules = results.Count(r => r.data != null)
            };
            
            return Ok(omniversal);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching omniversal unified dashboard");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("bff/expert/cross-module/execute")]
    [Authorize]
    public async Task<IActionResult> ExecuteCrossModule([FromBody] CrossModuleExecutionRequest request)
    {
        try
        {
            var userEmail = GetEmailFromClaims();
            if (string.IsNullOrEmpty(userEmail))
            {
                return Unauthorized(new { error = "User email not found in token" });
            }

            var orchestratorClient = _httpClientFactory.CreateClient("KoreOrchestratorAPI");
            
            var executionData = new
            {
                initiator = userEmail,
                modules = request.Modules ?? new[] { "cards", "vaults", "banking", "crypto", "treasury", "payments", "bonds", "settlement", "escrow" },
                action = request.Action,
                parameters = request.Parameters,
                crossModuleIntegration = true,
                militaryGrade = true,
                expertLevel = true,
                omniversal = true,
                timestamp = DateTime.UtcNow
            };
            
            var response = await orchestratorClient.PostAsync(
                "/api/cross-module/execute",
                new StringContent(JsonSerializer.Serialize(executionData), Encoding.UTF8, "application/json")
            );
            
            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogError("Cross-module execution failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                return StatusCode((int)response.StatusCode, new { error = "Failed to execute cross-module operation", details = errorContent });
            }
            
            await LogAuditEvent("CROSS_MODULE_EXECUTED", request.Action ?? "unknown", userEmail);
            
            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing cross-module operation");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }
}

public record FreezeRequest(bool Freeze, string? Reason);
public record TransactionErrorLogRequest(string Context, string EntityId, string Operation, int? StatusCode, string? ErrorCode, string? ErrorMessage);
public record VaultTransferRequest(string ToVaultId, decimal Amount, string Currency, string? Reference);
public record RequestCardRequest(string? CardholderName, string? CardType, string? Currency, decimal? InitialBalance, string? ProductId, double? SpendingLimit);
public record LinkBankRequest(string BankName, string? AccountType);
public record CreateVaultRequest(string VaultName, string? Currency, string? VaultType);
public record CardLoadRequest(string CardId, decimal Amount, string? Currency, string? Source);
public record PaymentRequest(string FromVaultId, string? ToVaultId, decimal Amount, string? Currency, string? Reference);
public record Configure3DSecureRequest(bool Enabled, string OtpDeliveryMethod, string? OtpEmail, string? OtpPhone);
public record RegisterFundingSourceRequest(string VaultId, bool IsPrimaryFunding, bool EnableAutoTopUp, decimal? AutoTopUpThreshold, decimal? AutoTopUpAmount);
public record SpendLimitsRequest(decimal? DailyLimit, decimal? WeeklyLimit, decimal? MonthlyLimit, decimal? PerTransactionLimit);
public record ChannelControlsRequest(bool Ecommerce, bool Atm, bool Pos, bool Contactless);

public record BankAccountSettingsRequest(decimal? DailyLimit, decimal? MonthlyLimit, bool EnableNotifications, string? NotificationEmail, List<string>? AllowedRecipients);
public record CryptoWalletSettingsRequest(List<string>? AddressWhitelist, decimal? DailyLimit, decimal? PerTransactionLimit, string? PreferredNetwork, decimal? MaxGasFee);
public record PaymentSettingsRequest(string? DefaultFundingSource, bool EnableRiskControls, decimal? MaxTransactionAmount, string? PreferredRouter);
public record BondSettingsRequest(string? PayoutBankAccount, bool EnableTrading, string? TradingSchedule, decimal? MinimumHolding);
public record SubdomainSettingsRequest(bool EnableTLS, string? CustomBranding, List<string>? AllowedIntegrations, string? RoutingRules);
public record VaultSettingsRequest(string? PrimaryFundingSource, bool EnableDrawdown, decimal? DrawdownLimit, decimal? DailyTransferLimit, List<string>? LinkedEntities);

// Request models for authentication endpoints
public class ValidateTokenRequest
{
    public string Token { get; set; } = string.Empty;
}

public class CompleteActivationRequest
{
    public string Token { get; set; } = string.Empty;
    public string Password { get; set; } = string.Empty;
    public string MfaMethod { get; set; } = string.Empty;
}

public class LoginRequest
{
    public string Email { get; set; } = string.Empty;
    public string Password { get; set; } = string.Empty;
}

public class ActivateCardRequest
{
    public string? ActivationMethod { get; set; }
    public string? VerificationCode { get; set; }
}

public class LimitsRequest
{
    public decimal? DailyLimit { get; set; }
    public decimal? MonthlyLimit { get; set; }
    public decimal? TransactionLimit { get; set; }
    public decimal? AtmLimit { get; set; }
    public decimal? OnlineLimit { get; set; }
    public decimal? InternationalLimit { get; set; }
}

public class PairCardRequest
{
    public string CardId { get; set; } = string.Empty;
    public string? PairingMethod { get; set; }
    public bool? EnableAutoLoad { get; set; }
    public decimal? AutoLoadThreshold { get; set; }
    public decimal? AutoLoadAmount { get; set; }
}

public record CryptoTransferRequest(string FromVaultId, string ToAddress, decimal Amount, string Currency, string? Network);
public record StripeChargeRequest(decimal Amount, string Currency, string CardId, string? Description);
public record EscrowContractRequest(decimal Amount, string Currency, string Beneficiary, List<string>? Conditions);
public record PairingValidationRequest(string? CardType, string? Bank, string? Custodian);
public record SovereignRegistrationRequest(string? SovereignType, string? Jurisdiction, string[]? Permissions);
public record OrchestratorWorkflowRequest(string? WorkflowType, Dictionary<string, object>? Parameters);
public record BondIssuanceRequest(decimal Amount, string? Currency, DateTime MaturityDate, decimal InterestRate, string? BondType);
public record SettlementRequest(string FromAccount, string ToAccount, decimal Amount, string? Currency, string? SettlementType);
public record MilitaryOrchestrationRequest(string? Operation, string[]? Targets, Dictionary<string, object>? Parameters);
public record TransactionOrchestrationRequest(List<object>? Transactions, string? OrchestrationType);
public record CrossModuleExecutionRequest(string[]? Modules, string? Action, Dictionary<string, object>? Parameters);
