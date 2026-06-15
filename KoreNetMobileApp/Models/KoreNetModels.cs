using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

public class Vault
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }
    
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;
    
    [JsonPropertyName("balance")]
    public decimal Balance { get; set; }
    
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = "Active";
    
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }
}

public class Payment
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }
    
    [JsonPropertyName("fromVaultId")]
    public Guid FromVaultId { get; set; }
    
    [JsonPropertyName("toAddress")]
    public string ToAddress { get; set; } = string.Empty;
    
    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }
    
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = "Pending";
    
    [JsonPropertyName("type")]
    public string Type { get; set; } = "Transfer";
    
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }
    
    [JsonPropertyName("pdfUrl")]
    public string? PdfUrl { get; set; }
}

public class Transfer
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }
    
    [JsonPropertyName("fromVaultId")]
    public Guid FromVaultId { get; set; }
    
    [JsonPropertyName("toVaultId")]
    public Guid? ToVaultId { get; set; }
    
    [JsonPropertyName("toAddress")]
    public string? ToAddress { get; set; }
    
    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }
    
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";
    
    [JsonPropertyName("network")]
    public string? Network { get; set; }
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = "Pending";
    
    [JsonPropertyName("transactionHash")]
    public string? TransactionHash { get; set; }
    
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }
}

public class BlockchainTransaction
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }
    
    [JsonPropertyName("network")]
    public string Network { get; set; } = "Bitcoin";
    
    [JsonPropertyName("transactionHash")]
    public string TransactionHash { get; set; } = string.Empty;
    
    [JsonPropertyName("fromAddress")]
    public string FromAddress { get; set; } = string.Empty;
    
    [JsonPropertyName("toAddress")]
    public string ToAddress { get; set; } = string.Empty;
    
    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = "Pending";
    
    [JsonPropertyName("confirmations")]
    public int Confirmations { get; set; }
    
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }
}

public class UserProfile
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("email")]
    public string Email { get; set; } = string.Empty;
    
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;
    
    [JsonPropertyName("role")]
    public string Role { get; set; } = "User";
    
    [JsonPropertyName("isSuperAdmin")]
    public bool IsSuperAdmin { get; set; }
    
    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }
}

public class AuthenticationRequest
{
    [JsonPropertyName("email")]
    public string Email { get; set; } = string.Empty;
    
    [JsonPropertyName("password")]
    public string Password { get; set; } = string.Empty;
}

public class AuthenticationResponse
{
    [JsonPropertyName("token")]
    public string Token { get; set; } = string.Empty;
    
    [JsonPropertyName("refreshToken")]
    public string? RefreshToken { get; set; }
    
    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }
    
    [JsonPropertyName("user")]
    public UserProfile? User { get; set; }
}

public class ApiResponse<T>
{
    [JsonPropertyName("success")]
    public bool Success { get; set; }
    
    [JsonPropertyName("data")]
    public T? Data { get; set; }
    
    [JsonPropertyName("message")]
    public string? Message { get; set; }
    
    [JsonPropertyName("errors")]
    public List<string>? Errors { get; set; }
}
