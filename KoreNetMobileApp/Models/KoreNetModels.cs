using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

/// <summary>
/// Vault model matching the verified `GET /api/v1/vaults` wire shape
/// (probe 2026-10-03): {vaultId, vaultName, balance, currency, owner,
/// issuedCards, pairedWallets, createdAt}. Vault ids are opaque strings,
/// not GUIDs.
/// </summary>
public class Vault
{
    [JsonPropertyName("vaultId")]
    public string VaultId { get; set; } = string.Empty;

    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }

    [JsonPropertyName("vaultName")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("owner")]
    public string? Owner { get; set; }

    [JsonPropertyName("issuedCards")]
    public List<string> IssuedCards { get; set; } = new();

    [JsonPropertyName("pairedWallets")]
    public List<string> PairedWallets { get; set; } = new();

    [JsonPropertyName("balance")]
    public decimal Balance { get; set; }

    [JsonPropertyName("currency")]
    public string Currency { get; set; } = "USD";

    [JsonPropertyName("status")]
    public string Status { get; set; } = "Active";

    [JsonPropertyName("provenance")]
    public DataProvenance? Provenance { get; set; }

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Source-labelled balance provenance — e.g. "KoreNet ledger", never bare "confirmed".</summary>
    [JsonIgnore]
    public string ProvenanceLabel => ProvenanceDisplay.ToLabel(Provenance);
}

/// <summary>Paginated envelope returned by GET /api/v1/vaults.</summary>
public sealed class VaultListResponse
{
    [JsonRequired, JsonPropertyName("totalCount")] public int TotalCount { get; set; }
    [JsonPropertyName("page")] public int Page { get; set; }
    [JsonPropertyName("pageSize")] public int PageSize { get; set; }
    [JsonRequired, JsonPropertyName("vaults")] public List<Vault> Vaults { get; set; } = new();
}

public class Payment
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }
    
    [JsonPropertyName("fromVaultId")]
    public string FromVaultId { get; set; } = string.Empty;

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

    [JsonPropertyName("provenance")]
    public DataProvenance? Provenance { get; set; }

    [JsonPropertyName("transitions")]
    public List<StatusTransition> Transitions { get; set; } = new();

    /// <summary>Canonical lifecycle status mapped from the backend wire value.</summary>
    [JsonIgnore]
    public PaymentStatusDescriptor StatusInfo => PaymentStatusCatalog.Describe(PaymentStatusCatalog.FromWire(Status));

    [JsonIgnore]
    public string ProvenanceLabel => ProvenanceDisplay.ToLabel(Provenance);
}

public class Transfer
{
    [JsonPropertyName("id")]
    public Guid Id { get; set; }
    
    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }
    
    [JsonPropertyName("fromVaultId")]
    public string FromVaultId { get; set; } = string.Empty;

    [JsonPropertyName("toVaultId")]
    public string? ToVaultId { get; set; }
    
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

    [JsonPropertyName("transitions")]
    public List<StatusTransition> Transitions { get; set; } = new();

    [JsonPropertyName("createdAt")]
    public DateTime CreatedAt { get; set; }

    [JsonIgnore]
    public PaymentStatusDescriptor StatusInfo => PaymentStatusCatalog.Describe(PaymentStatusCatalog.FromWire(Status));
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

/// <summary>Verified login contract: POST id.* /api/v1/auth/login {username, password}.</summary>
public class AuthenticationRequest
{
    [JsonPropertyName("username")]
    public string Username { get; set; } = string.Empty;

    [JsonPropertyName("password")]
    public string Password { get; set; } = string.Empty;
}

public class AuthenticationResponse
{
    /// <summary>FastAPI-style token field.</summary>
    [JsonPropertyName("access_token")]
    public string? AccessToken { get; set; }

    /// <summary>Alternate field some KoreNet endpoints emit.</summary>
    [JsonPropertyName("token")]
    public string? Token { get; set; }

    [JsonPropertyName("refresh_token")]
    public string? RefreshTokenSnake { get; set; }

    [JsonPropertyName("refreshToken")]
    public string? RefreshTokenCamel { get; set; }

    [JsonPropertyName("expires_in")]
    public int? ExpiresIn { get; set; }

    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    [JsonPropertyName("user")]
    public UserProfile? User { get; set; }

    [JsonIgnore]
    public string EffectiveToken => AccessToken ?? Token ?? string.Empty;

    [JsonIgnore]
    public string? RefreshToken => RefreshTokenSnake ?? RefreshTokenCamel;
}

// ApiResponse<T> removed — all API calls now return ApiResult<T>
// (Services/Api/ApiResult.cs) with classified errors and correlation refs.
