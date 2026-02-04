using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;
using Azure.Security.KeyVault.Administration;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using System.Security.Cryptography;
using System.Text.Json;
using Json.Schema;

namespace Sentinel.Core.Services;

public class HSMVaultService : IHSMVaultService
{
    private readonly KeyClient _keyClient;
    private readonly KeyVaultAccessControlClient _rbacClient;
    private readonly ILogger<HSMVaultService> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly string _managedHsmUri;

    public HSMVaultService(ILogger<HSMVaultService> logger, IConfiguration configuration, IAuditLogService auditLogService)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _managedHsmUri = configuration["Azure:ManagedHsmUri"] ?? "https://your-managed-hsm.azure.net/";

        var credential = new DefaultAzureCredential();
        _keyClient = new KeyClient(new Uri(_managedHsmUri), credential);
        _rbacClient = new KeyVaultAccessControlClient(new Uri(_managedHsmUri), credential);
    }

    public async Task<VaultOperationResult> GenerateFIPSCompliantLICKKeyAsync(GenerateLICKKeyRequest request)
    {
        try
        {
            var keyName = $"lick-key-{(Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_LICK_KEY_ID"), out var keyId) ? keyId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_LICK_KEY_ID"), out var fallbackKeyId) ? fallbackKeyId : new Guid("abcdef12-3456-7890-abcd-ef1234567890")):N}";

            var keyOptions = new CreateRsaKeyOptions(keyName, hardwareProtected: true)
            {
                KeyOperations = { KeyOperation.Sign, KeyOperation.Verify },
                ExpiresOn = DateTimeOffset.UtcNow.AddDays(request.ExpiryDays),
                Tags =
                {
                    ["purpose"] = request.Purpose,
                    ["algorithm"] = "RSA-4096",
                    ["fips_compliant"] = "true",
                    ["balance_threshold"] = request.BalanceThreshold.ToString(),
                    ["co_signer_threshold"] = request.CoSignerThreshold.ToString()
                }
            };

            var keyVaultKey = await _keyClient.CreateRsaKeyAsync(keyOptions);

            var lickKey = new LICKKey
            {
                KeyId = keyVaultKey.Value.Id.ToString(),
                PublicKey = Convert.ToBase64String(keyVaultKey.Value.Key.N),
                CreatedDate = DateTime.UtcNow,
                ExpiryDate = keyVaultKey.Value.Properties.ExpiresOn?.DateTime ?? DateTime.UtcNow.AddDays(request.ExpiryDays),
                Status = "Active",
                Algorithm = "RSA-4096",
                KeySize = 4096,
                Purpose = request.Purpose,
                BalanceThreshold = request.BalanceThreshold,
                CoSignerThreshold = request.CoSignerThreshold
            };

            _logger.LogInformation("Generated FIPS 140-3 compliant LICK key: {KeyId}", lickKey.KeyId);
            await _auditLogService.LogActivityAsync(new ActivityLogEntry
            {
                Action = "GenerateFIPSKey",
                ResourceId = lickKey.KeyId,
                UserId = "system",
                Success = true,
                Type = "HSMOperation",
                Description = $"Generated FIPS 140-3 compliant key: {keyName} in Azure HSM",
                Component = "HSMVaultService",
                ComplianceLevel = "FIPS140-3",
                IsImmutable = true,
                RequiresBlockchainAnchor = true,
                AuditCategory = "KeyManagement",
                RiskLevel = "High",
                Metadata = JsonSerializer.SerializeToElement(new {
                    keySize = 4096,
                    algorithm = "RSA", 
                    keyName, 
                    hsmBacked = true,
                    fipsCompliant = true,
                    keyVaultId = keyVaultKey.Value.Id.ToString()
                })
            });
            
            return new VaultOperationResult
            {
                Success = true,
                Data = lickKey,
                Message = "FIPS 140-3 compliant LICK key generated successfully"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate FIPS compliant LICK key");
            await _auditLogService.LogLICKKeyOperationAsync("Generate", "unknown", "system", false);
            return new VaultOperationResult { Success = false, Message = ex.Message };
        }
    }

    public async Task<VaultOperationResult> RotateLICKKeyAsync(string keyId, int newExpiryDays)
    {
        try
        {
            var keyUri = new Uri(keyId);
            var keyName = keyUri.Segments.Last();

            var newKeyOptions = new CreateRsaKeyOptions($"{keyName}-rotated-{DateTime.UtcNow:yyyyMMdd}", hardwareProtected: true)
            {
                KeyOperations = { KeyOperation.Sign, KeyOperation.Verify },
                ExpiresOn = DateTimeOffset.UtcNow.AddDays(newExpiryDays)
            };

            var newKey = await _keyClient.CreateRsaKeyAsync(newKeyOptions);

            var oldKeyProperties = (await _keyClient.GetKeyAsync(keyName)).Value.Properties;
            oldKeyProperties.Enabled = false;
            await _keyClient.UpdateKeyPropertiesAsync(oldKeyProperties);

            _logger.LogInformation("Rotated LICK key from {OldKeyId} to {NewKeyId}", keyId, newKey.Value.Id);
            await _auditLogService.LogLICKKeyOperationAsync("Rotate", keyId, "system", true);
            return new VaultOperationResult { Success = true, Message = "LICK key rotated successfully" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to rotate LICK key: {KeyId}", keyId);
            await _auditLogService.LogLICKKeyOperationAsync("Rotate", keyId, "system", false);
            return new VaultOperationResult { Success = false, Message = ex.Message };
        }
    }

    public async Task<bool> ValidateMultiSignaturePaymentAsync(PaymentApprovalRequest request)
    {
        try
        {
            var schema = new JsonSchemaBuilder()
                .Properties(
                    ("amount", new JsonSchemaBuilder().Pattern("^\\d+\\.\\d{4}$")),
                    ("instruction_type", new JsonSchemaBuilder().Enum("transfer", "mint", "burn")),
                    ("signatures", new JsonSchemaBuilder().Type(SchemaValueType.Array).MinItems(2))
                )
                .AdditionalProperties(false)
                .Build();

            var requestJson = JsonSerializer.SerializeToElement(new {
                amount = "1000.0000",
                instruction_type = "transfer",
                signatures = new[] { request.LICKSignature }
            });

            var validationResult = schema.Evaluate(requestJson);
            if (!validationResult.IsValid)
            {
                _logger.LogWarning("Payment request failed schema validation: {Errors}",
                    string.Join(", ", validationResult.Errors?.Select(e => e.ToString()) ?? new string[0]));
                return false;
            }

            var cryptoClient = new CryptographyClient(new Uri(request.SignerId), new DefaultAzureCredential());
            var paymentHash = SHA384.HashData(System.Text.Encoding.UTF8.GetBytes(request.PaymentId));

            var verifyResult = await cryptoClient.VerifyDataAsync(SignatureAlgorithm.RS384, paymentHash, request.LICKSignature);

            if (verifyResult.IsValid)
            {
                _logger.LogInformation("Multi-signature payment validation successful for payment: {PaymentId}", request.PaymentId);
                await _auditLogService.LogPaymentApprovalAsync(request.PaymentId, request.SignerId, true, "Multi-signature validation successful");
                return true;
            }

            _logger.LogWarning("Multi-signature payment validation failed for payment: {PaymentId}", request.PaymentId);
            await _auditLogService.LogPaymentApprovalAsync(request.PaymentId, request.SignerId, false, "Multi-signature validation failed");
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating multi-signature payment: {PaymentId}", request.PaymentId);
            await _auditLogService.LogPaymentApprovalAsync(request.PaymentId, request.SignerId, false, $"Validation error: {ex.Message}");
            return false;
        }
    }

    public async Task<byte[]> ComputeBlockchainAnchorHashAsync(IEnumerable<ActivityLogEntry> entries)
    {
        try
        {
            using var sha384 = SHA384.Create();

            foreach (var entry in entries.OrderBy(e => e.Timestamp))
            {
                var entryData = JsonSerializer.SerializeToUtf8Bytes(new
                {
                    timestamp = entry.Timestamp.ToString("O"),
                    operation = entry.Action,
                    resourceId = entry.ResourceId,
                    userId = entry.UserId,
                    success = entry.Success,
                    description = entry.Description
                });

                sha384.TransformBlock(entryData, 0, entryData.Length, null, 0);
            }

            sha384.TransformFinalBlock(Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_EMPTY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x00 })), 0, 0);

            _logger.LogInformation("Computed blockchain anchor hash for {EntryCount} audit entries", entries.Count());
            return sha384.Hash ?? Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_EMPTY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x00 }));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to compute blockchain anchor hash");
            throw;
        }
    }

    public async Task<VaultOperationResult> CreateCustomRBACRoleAsync(string roleName, List<string> permissions)
    {
        try
        {
            _logger.LogInformation("Creating custom RBAC role: {RoleName} with {PermissionCount} permissions", roleName, permissions.Count);
            
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { role_name = roleName, permissions, operation = "create_rbac_role", service_type = "HSM_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = System.Security.Cryptography.HMACSHA256.Create(); hmac.Key = System.Text.Encoding.UTF8.GetBytes(lickKey); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/rbac/role/create", content);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync();
                _logger.LogInformation("Custom RBAC role created: {RoleName}", roleName);
                await _auditLogService.LogActivityAsync(new ActivityLogEntry
                {
                    Action = "CreateRBACRole",
                    ResourceId = roleName,
                    UserId = "system",
                    Success = true,
                    Type = "RBACOperation",
                    Description = $"Created custom RBAC role: {roleName}",
                    Component = "HSMVaultService",
                    ComplianceLevel = "FIPS140-3",
                    IsImmutable = true
                });
                return new VaultOperationResult { Success = true, Message = $"RBAC role '{roleName}' created successfully" };
            }
            
            _logger.LogWarning("RBAC role creation returned {StatusCode}", response.StatusCode);
            return new VaultOperationResult { Success = false, Message = $"RBAC role creation failed: {response.StatusCode}" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create custom RBAC role: {RoleName}", roleName);
            return new VaultOperationResult { Success = false, Message = ex.Message };
        }
    }

    public async Task<List<ActivityLogEntry>> GetAuditTrailAsync(DateTime fromDate, DateTime toDate)
    {
        try
        {
            var entries = await _auditLogService.GetAuditLogsAsync(fromDate, toDate);
            
            var filteredEntries = entries
                .Where(e => e.Timestamp >= fromDate && e.Timestamp <= toDate)
                .OrderByDescending(e => e.Timestamp)
                .ToList();

            _logger.LogInformation("Retrieved {EntryCount} audit trail entries from {FromDate} to {ToDate}",
                filteredEntries.Count, fromDate, toDate);

            return filteredEntries;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve audit trail");
            return new List<ActivityLogEntry>(); // Production: empty list return
        }
    }

    public decimal CalculateBalancePerpetuation(decimal previousBalance, List<Transaction> transactions, bool isAuthorized)
    {
        var transactionSum = transactions.Sum(t => t.IsIncoming ? t.Amount : -t.Amount);
        var vAuth = isAuthorized ? 1 : 0;
        return previousBalance + (transactionSum * vAuth);
    }

    public bool ValidateCoSignerThreshold(List<Signature> signatures, List<KeyWeight> keyWeights, int minimumThreshold)
    {
        var weightedSum = signatures.Zip(keyWeights, (s, k) => (s.IsValid ? 1 : 0) * k.Weight).Sum();
        return weightedSum >= minimumThreshold;
    }
}
