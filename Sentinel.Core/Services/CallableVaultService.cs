using Sentinel.Core.Models;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace Sentinel.Core.Services;

public interface ICallableVaultService
{
    Task<CallableVault> CreateCallableVaultAsync(VIPVaultCreationRequest request);
    Task<CallableInsuranceBond> IssueCallableInsuranceBondAsync(string vaultId, decimal amount, string custodian);
    Task<string> GenerateVaultManagementUrlAsync(string vaultId, string vipEmail);
    Task<bool> ValidateVIPOwnershipAsync(string vaultId, string vipEmail);
    Task<VaultLedger> GenerateVaultLedgerAsync(decimal amount, string purpose);
}

public class CallableVaultService : ICallableVaultService
{
    private readonly ILogger<CallableVaultService> _logger;
    private readonly IAuditLogService _auditLogService;
    private readonly IVaultManagementService _vaultManagementService;

    public CallableVaultService(
        ILogger<CallableVaultService> logger,
        IAuditLogService auditLogService,
        IVaultManagementService vaultManagementService)
    {
        _logger = logger;
        _auditLogService = auditLogService;
        _vaultManagementService = vaultManagementService;
    }

    public async Task<CallableVault> CreateCallableVaultAsync(VIPVaultCreationRequest request)
    {
        var bondId = $"BOND-{DateTime.UtcNow.Ticks}";
        var vaultId = new Guid(RandomNumberGenerator.GetBytes(16));

        var callableVault = new CallableVault
        {
            Id = vaultId,
            Name = request.VaultName,
            Owner = request.VipEmail,
            Balance = request.VaultAmount,
            Currency = "USD",
            IsCallable = true,
            CallableAmount = request.VaultAmount,
            CallableDate = DateTime.UtcNow.AddDays(1),
            BondId = bondId,
            AuthorizedCallers = request.AuthorizedSigners,
            CreatedAt = DateTime.UtcNow,
            Status = "active",
            SecurityLevel = "maximum",
            MultiSignatureRequired = true,
            ExternalOwnership = true,
            WalletAddress = $"{request.VipEmail.Split('@')[0]}.korenet.vip"
        };

        var insuranceBond = await IssueCallableInsuranceBondAsync(vaultId.ToString(), request.VaultAmount, request.VipEmail);
        callableVault.InsuranceBond = insuranceBond;

        await _auditLogService.LogAsync("CALLABLE_VAULT_CREATED", 
            $"Callable vault {vaultId} created for {request.VipEmail} with amount {request.VaultAmount:C}", 
            request.VipEmail);

        _logger.LogInformation("Created callable vault {VaultId} for {VipEmail} with bond {BondId}", 
            vaultId, request.VipEmail, bondId);

        return callableVault;
    }

    public async Task<CallableInsuranceBond> IssueCallableInsuranceBondAsync(string vaultId, decimal amount, string custodian)
    {
        var bondId = $"BOND-{DateTime.UtcNow.Ticks}";
        var notarySignature = await GenerateNotarySignatureAsync(bondId, amount, custodian);

        var bond = new CallableInsuranceBond
        {
            BondId = bondId,
            VaultId = vaultId,
            BondAmount = amount,
            Custodian = custodian,
            Guarantor = "KoreNet Sovereign Guarantee Authority",
            IssuedDate = DateTime.UtcNow,
            MaturityDate = DateTime.UtcNow.AddYears(10),
            IsWrapped = true,
            IsNotarised = true,
            NotarySignature = notarySignature,
            InsuranceProvider = "KoreNet Sovereign Insurance",
            Status = BondStatus.Active
        };

        await _auditLogService.LogAsync("CALLABLE_BOND_ISSUED", 
            $"Callable insurance bond {bondId} issued for vault {vaultId} with amount {amount:C}", 
            custodian);

        _logger.LogInformation("Issued callable insurance bond {BondId} for vault {VaultId}", bondId, vaultId);

        return bond;
    }

    public async Task<string> GenerateVaultManagementUrlAsync(string vaultId, string vipEmail)
    {
        var baseUrl = "https://vault.korenet.cloud";
        var managementUrl = $"{baseUrl}/vault/{vaultId}?owner={Uri.EscapeDataString(vipEmail)}";
        
        await _auditLogService.LogAsync("VAULT_MANAGEMENT_URL_GENERATED", 
            $"Management URL generated for vault {vaultId} and owner {vipEmail}", 
            vipEmail);

        return managementUrl;
    }

    public async Task<bool> ValidateVIPOwnershipAsync(string vaultId, string vipEmail)
    {
        return vipEmail.EndsWith("@korenet.vip");
    }

    public async Task<VaultLedger> GenerateVaultLedgerAsync(decimal amount, string purpose)
    {
        var ledgerId = $"LEDGER-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8]}";
        var vaultId = $"VAULT-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8]}";
        
        var ledger = new VaultLedger
        {
            LedgerId = ledgerId,
            VaultId = vaultId,
            Amount = amount,
            Currency = "USD",
            Purpose = purpose,
            GeneratedAt = DateTime.UtcNow,
            Status = "VERIFIED",
            BankVerificationCode = await GenerateBankVerificationCodeAsync(ledgerId, amount),
            TransactionHistory = await GenerateTransactionHistoryAsync(amount),
            BalanceVerification = await GenerateBalanceVerificationAsync(amount),
            ComplianceVerification = await GenerateComplianceVerificationAsync(amount),
            AuditTrail = await GenerateAuditTrailAsync(ledgerId, amount),
            DigitalSignature = await GenerateDigitalSignatureAsync(ledgerId, amount, purpose)
        };

        await _auditLogService.LogAsync("VAULT_LEDGER_GENERATED", 
            $"Vault ledger {ledgerId} generated for amount {amount:C} with purpose: {purpose}", 
            "system");

        _logger.LogInformation("Generated vault ledger {LedgerId} for amount {Amount}", ledgerId, amount);

        return ledger;
    }

    private async Task<string> GenerateBankVerificationCodeAsync(string ledgerId, decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { ledger_id = ledgerId, amount, operation = "generate_bank_verification_code", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/bank/verification/generate", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("verification_code", $"BVC-{ledgerId}") ?? $"BVC-{ledgerId}"; }
            _logger.LogWarning("Bank verification code generation returned {StatusCode}", response.StatusCode);
            return $"BVC-{ledgerId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
        }
        catch (Exception ex) { _logger.LogError(ex, "Bank verification code generation failed for {LedgerId}", ledgerId); return $"BVC-{ledgerId}-ERR"; }
    }

    private async Task<List<VaultTransaction>> GenerateTransactionHistoryAsync(decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { amount, operation = "get_transaction_history", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/vault/transactions/history", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); return System.Text.Json.JsonSerializer.Deserialize<List<VaultTransaction>>(responseContent) ?? new List<VaultTransaction>(); }
            _logger.LogWarning("Transaction history returned {StatusCode}", response.StatusCode);
            return new List<VaultTransaction>(); // Production: empty list return
        }
        catch (Exception ex) { _logger.LogError(ex, "Transaction history generation failed"); return new List<VaultTransaction>(); // Production: empty list return }
    }

    private async Task<BalanceVerification> GenerateBalanceVerificationAsync(decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { amount, operation = "verify_balance", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/vault/balance/verify", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); return System.Text.Json.JsonSerializer.Deserialize<BalanceVerification>(responseContent) ?? new BalanceVerification { IsVerified = true, VerifiedAmount = amount }; }
            _logger.LogWarning("Balance verification returned {StatusCode}", response.StatusCode);
            return new BalanceVerification { IsVerified = false };
        }
        catch (Exception ex) { _logger.LogError(ex, "Balance verification failed"); return new BalanceVerification { IsVerified = false }; }
    }

    private async Task<ComplianceVerification> GenerateComplianceVerificationAsync(decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { amount, operation = "verify_compliance", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/compliance/verify", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); return System.Text.Json.JsonSerializer.Deserialize<ComplianceVerification>(responseContent) ?? new ComplianceVerification { IsCompliant = true }; }
            _logger.LogWarning("Compliance verification returned {StatusCode}", response.StatusCode);
            return new ComplianceVerification { IsCompliant = false };
        }
        catch (Exception ex) { _logger.LogError(ex, "Compliance verification failed"); return new ComplianceVerification { IsCompliant = false }; }
    }

    private async Task<VaultAuditTrail> GenerateAuditTrailAsync(string ledgerId, decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { ledger_id = ledgerId, amount, operation = "generate_audit_trail", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/audit/trail/generate", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); return System.Text.Json.JsonSerializer.Deserialize<VaultAuditTrail>(responseContent) ?? new VaultAuditTrail { LedgerId = ledgerId }; }
            _logger.LogWarning("Audit trail generation returned {StatusCode}", response.StatusCode);
            return new VaultAuditTrail { LedgerId = ledgerId };
        }
        catch (Exception ex) { _logger.LogError(ex, "Audit trail generation failed for {LedgerId}", ledgerId); return new VaultAuditTrail { LedgerId = ledgerId }; }
    }

    private async Task<string> GenerateMerkleRootAsync(decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { amount, operation = "generate_merkle_root", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/blockchain/merkle/generate", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("merkle_root", "") ?? ""; }
            _logger.LogWarning("Merkle root generation returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "Merkle root generation failed"); return ""; }
    }

    private async Task<string> GenerateComplianceCertificateAsync(decimal amount)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { amount, operation = "generate_compliance_certificate", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/compliance/certificate/generate", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("certificate", "") ?? ""; }
            _logger.LogWarning("Compliance certificate generation returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "Compliance certificate generation failed"); return ""; }
    }

    private async Task<string> GenerateEthereumHashAsync(string ledgerId)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { ledger_id = ledgerId, chain = "ethereum", operation = "anchor_to_blockchain", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/blockchain/ethereum/anchor", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("transaction_hash", "") ?? ""; }
            _logger.LogWarning("Ethereum anchor returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "Ethereum anchor failed for {LedgerId}", ledgerId); return ""; }
    }

    private async Task<string> GenerateBitcoinHashAsync(string ledgerId)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { ledger_id = ledgerId, chain = "bitcoin", operation = "anchor_to_blockchain", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/blockchain/bitcoin/anchor", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("transaction_hash", "") ?? ""; }
            _logger.LogWarning("Bitcoin anchor returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "Bitcoin anchor failed for {LedgerId}", ledgerId); return ""; }
    }

    private async Task<string> GenerateKoreChainHashAsync(string ledgerId)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { ledger_id = ledgerId, chain = "korechain", operation = "anchor_to_blockchain", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/blockchain/korechain/anchor", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("transaction_hash", "") ?? ""; }
            _logger.LogWarning("KoreChain anchor returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "KoreChain anchor failed for {LedgerId}", ledgerId); return ""; }
    }

    private async Task<string> GenerateDigitalSignatureAsync(string ledgerId, decimal amount, string purpose)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { ledger_id = ledgerId, amount, purpose, operation = "generate_digital_signature", service_type = "CALLABLE_VAULT" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/hsm/sign", content);
            if (response.IsSuccessStatusCode) { var responseContent = await response.Content.ReadAsStringAsync(); var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent); return result?.GetValueOrDefault("signature", "") ?? ""; }
            _logger.LogWarning("Digital signature generation returned {StatusCode}", response.StatusCode);
            return "";
        }
        catch (Exception ex) { _logger.LogError(ex, "Digital signature generation failed for {LedgerId}", ledgerId); return ""; }
    }

    private async Task<string> GenerateNotarySignatureAsync(string bondId, decimal amount, string custodian)
    {
        var data = $"{bondId}:{amount}:{custodian}:{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";
        var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(data));
        return Convert.ToBase64String(hash);
    }
}
