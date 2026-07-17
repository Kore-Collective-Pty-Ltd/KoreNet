using System.Text.Json;

namespace KoreVault.CreditReconciliation.Services;

public class KoreIDIntegrationService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<KoreIDIntegrationService> _logger;
    private readonly IConfiguration _configuration;
    private readonly bool _validateUserStatus;
    private readonly bool _autoRegister;

    public KoreIDIntegrationService(
        HttpClient httpClient,
        ILogger<KoreIDIntegrationService> logger,
        IConfiguration configuration)
    {
        _httpClient = httpClient;
        _logger = logger;
        _configuration = configuration;
        _validateUserStatus = _configuration.GetValue<bool>("Integration:KoreID:ValidateUserStatus", true);
        _autoRegister = _configuration.GetValue<bool>("Integration:KoreID:AutoRegisterIfMissing", false);
    }

    public async Task<UserInfo?> ValidateUserAsync(string address, CancellationToken cancellationToken)
    {
        try
        {
            var koreIdBaseUrl = _configuration["Integration:KoreID:BaseUrl"] ?? "https://koreid.korenet.cloud";
            var response = await _httpClient.GetAsync(
                $"{koreIdBaseUrl}/api/users/by-address/{address}", 
                cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                var userInfo = JsonSerializer.Deserialize<UserInfo>(content);
                
                if (_validateUserStatus && userInfo?.Status != "ACTIVE")
                {
                    _logger.LogWarning("User {UserId} is not active: {Status}", userInfo?.UserId, userInfo?.Status);
                    return null;
                }

                return userInfo;
            }
            else if (response.StatusCode == System.Net.HttpStatusCode.NotFound && _autoRegister)
            {
                _logger.LogInformation("User not found for address {Address}, auto-registering", address);
                return await AutoRegisterUserAsync(address, cancellationToken);
            }

            _logger.LogWarning("Failed to validate user for address {Address}: {StatusCode}", address, response.StatusCode);
            return null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating user for address {Address}", address);
            return null;
        }
    }

    private async Task<UserInfo?> AutoRegisterUserAsync(string address, CancellationToken cancellationToken)
    {
        try
        {
            var koreIdBaseUrl = _configuration["Integration:KoreID:BaseUrl"] ?? "https://koreid.korenet.cloud";
            var registrationData = new
            {
                walletAddress = address,
                registrationType = "AUTO_CRYPTO_DEPOSIT",
                status = "PENDING_VERIFICATION"
            };

            var response = await _httpClient.PostAsJsonAsync(
                $"{koreIdBaseUrl}/api/users/auto-register", 
                registrationData, 
                cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                var userInfo = JsonSerializer.Deserialize<UserInfo>(content);
                _logger.LogInformation("Auto-registered user {UserId} for address {Address}", userInfo?.UserId, address);
                return userInfo;
            }

            _logger.LogError("Failed to auto-register user for address {Address}: {StatusCode}", address, response.StatusCode);
            return null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error auto-registering user for address {Address}", address);
            return null;
        }
    }
}

public class UserInfo
{
    public string UserId { get; set; } = string.Empty;
    public string? Email { get; set; }
    public string? WalletAddress { get; set; }
    public string Status { get; set; } = "PENDING";
    public DateTime CreatedAt { get; set; }
}
