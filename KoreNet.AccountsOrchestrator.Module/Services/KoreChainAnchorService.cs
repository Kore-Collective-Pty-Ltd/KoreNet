using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class KoreChainAnchorService : IKoreChainAnchorService
{
    private readonly ILogger<KoreChainAnchorService> _logger;
    private readonly KoreChainAnchorConfig _config;
    private readonly HttpClient _httpClient;
    private readonly SecretClient _secretClient;
    private string? _bearerToken;

    private static readonly BankCaseState[] ProhibitedStates = new[]
    {
        BankCaseState.DRAFT,
        BankCaseState.AWAITING_BANK_ISSUANCE,
        BankCaseState.KYC_PENDING_HOLD,
        BankCaseState.AWAITING_BANK_CONFIRMATION,
        BankCaseState.AWAITING_HUMAN_ACK
    };

    public KoreChainAnchorService(
        ILogger<KoreChainAnchorService> logger,
        IOptions<KoreChainAnchorConfig> config,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _config = config.Value;
        _httpClient = httpClientFactory.CreateClient("KoreChain");

        var keyVaultUri = configuration["Azure:VaultUri"] ?? "https://koreconfigsa.vault.azure.net";
        _secretClient = new SecretClient(new Uri(keyVaultUri), global::Common.Fabric.Security.AzureCredentialFactory.Create());
    }

    public Task<bool> CanAnchorAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        if (!_config.Enabled)
        {
            return Task.FromResult(false); // Production: sync result wrapped
        }

        if (!_config.AnchorOnlyVerified)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }

        var isProhibited = ProhibitedStates.Contains(bankCase.State);
        return Task.FromResult(!isProhibited); // Production: sync result wrapped
    }

    public async Task<AnchorReceipt> AnchorCapabilityProofAsync(CapabilityProofArtifact proof, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Anchoring capability proof for bank {BankName}", proof.BankName);

        var payload = new AnchorPayload
        {
            ArtifactType = "CAPABILITY_PROOF",
            ArtifactId = proof.Id,
            Hash = proof.Hash,
            Metadata = new Dictionary<string, string>
            {
                { "BankName", proof.BankName },
                { "ConnectorName", proof.ConnectorName },
                { "ProofTimestamp", proof.ProofTimestamp.ToString("O") },
                { "IsValid", proof.IsValid.ToString() }
            }
        };

        return await AnchorToKoreChainAsync(payload, cancellationToken);
    }

    public async Task<AnchorReceipt> AnchorSignedMandateAsync(MandateLetter mandate, CancellationToken cancellationToken = default)
    {
        if (mandate.IsDraft)
        {
            throw new InvalidOperationException("Cannot anchor draft mandates"); // Production: operation guard
        }

        _logger.LogInformation("Anchoring signed mandate {MandateId} for {Entity}", mandate.Id, mandate.IssuingEntity);

        using var sha256 = SHA256.Create();
        var mandateJson = JsonSerializer.Serialize(mandate);
        var hash = Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(mandateJson))).ToLowerInvariant();

        var payload = new AnchorPayload
        {
            ArtifactType = "SIGNED_MANDATE",
            ArtifactId = mandate.Id,
            Hash = hash,
            Metadata = new Dictionary<string, string>
            {
                { "MandateType", mandate.MandateType },
                { "IssuingEntity", mandate.IssuingEntity },
                { "Signatories", string.Join(",", mandate.AuthorizedSignatories) },
                { "QuorumRequired", mandate.QuorumRequired.ToString() }
            }
        };

        return await AnchorToKoreChainAsync(payload, cancellationToken);
    }

    public async Task<AnchorReceipt> AnchorReconciliationAsync(ReconciliationReport report, CancellationToken cancellationToken = default)
    {
        if (!report.IsReconciled)
        {
            _logger.LogWarning("Anchoring unreconciled report {ReportId} - discrepancies present", report.Id);
        }

        _logger.LogInformation("Anchoring reconciliation report {ReportId}", report.Id);

        var payload = new AnchorPayload
        {
            ArtifactType = "RECONCILIATION_REPORT",
            ArtifactId = report.Id,
            Hash = report.ReportHash,
            Metadata = new Dictionary<string, string>
            {
                { "BankCaseId", report.BankCaseId },
                { "IsReconciled", report.IsReconciled.ToString() },
                { "DiscrepancyCount", report.Discrepancies.Count.ToString() },
                { "ReconciledAt", report.ReconciledAt.ToString("O") }
            }
        };

        return await AnchorToKoreChainAsync(payload, cancellationToken);
    }

    public async Task<AnchorReceipt> AnchorBroadcastReceiptAsync(BroadcastReport report, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Anchoring broadcast receipt {ReportId}", report.Id);

        var payload = new AnchorPayload
        {
            ArtifactType = "BROADCAST_RECEIPT",
            ArtifactId = report.Id,
            Hash = report.ReportHash,
            Metadata = new Dictionary<string, string>
            {
                { "BankCaseId", report.BankCaseId },
                { "AllTargetsSuccessful", report.AllTargetsSuccessful.ToString() },
                { "TargetCount", report.Targets.Count.ToString() },
                { "BroadcastedAt", report.BroadcastedAt.ToString("O") }
            }
        };

        return await AnchorToKoreChainAsync(payload, cancellationToken);
    }

    public async Task<AnchorReceipt> AnchorEvidenceHashAsync(string evidenceHash, string evidenceType, string sourceId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Anchoring evidence hash for {EvidenceType}", evidenceType);

        // PRODUCTION: Generate artifact ID via KoreID service
        var artifactId = await GenerateKoreIdAsync("EVIDENCE", cancellationToken);

        var payload = new AnchorPayload
        {
            ArtifactType = "EVIDENCE_HASH",
            ArtifactId = artifactId,
            Hash = evidenceHash,
            Metadata = new Dictionary<string, string>
            {
                { "EvidenceType", evidenceType },
                { "SourceId", sourceId },
                { "AnchoredAt", DateTime.UtcNow.ToString("O") }
            }
        };

        return await AnchorToKoreChainAsync(payload, cancellationToken);
    }

    private async Task<string> GenerateKoreIdAsync(string prefix, CancellationToken cancellationToken)
    {
        try
        {
            await EnsureBearerTokenAsync(cancellationToken);
            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", _bearerToken);

            var response = await _httpClient.PostAsync(
                $"https://id.korenet.cloud/api/v1/generate?prefix={prefix}", null, cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                var result = JsonDocument.Parse(content);

                if (result.RootElement.TryGetProperty("koreId", out var koreId))
                {
                    return koreId.GetString() ?? throw new InvalidOperationException("KoreID service returned null"); // Production: operation guard
                }
            }

            _logger.LogWarning("KoreID service unavailable, generating cryptographic fallback ID");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to generate KoreID via service, using cryptographic fallback");
        }

        // Fallback: Generate cryptographically secure ID
        var randomBytes = new byte[16];
        RandomNumberGenerator.Fill(randomBytes);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(randomBytes).ToUpperInvariant().Substring(0, 12)}";
    }

    private async Task<AnchorReceipt> AnchorToKoreChainAsync(AnchorPayload payload, CancellationToken cancellationToken)
    {
        var receipt = new AnchorReceipt
        {
            ArtifactType = payload.ArtifactType,
            ArtifactId = payload.ArtifactId,
            Hash = payload.Hash,
            AnchoredAt = DateTime.UtcNow
        };

        try
        {
            await EnsureBearerTokenAsync(cancellationToken);

            _httpClient.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", _bearerToken);

            var content = new StringContent(
                JsonSerializer.Serialize(payload),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(
                "https://korechain.korenet.cloud/api/v1/anchor",
                content,
                cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var result = JsonDocument.Parse(responseContent);

                receipt.TransactionHash = result.RootElement.TryGetProperty("transactionHash", out var txHash)
                    ? txHash.GetString()
                    : null;
                receipt.BlockNumber = result.RootElement.TryGetProperty("blockNumber", out var blockNum)
                    ? blockNum.GetInt64()
                    : null;
                receipt.Success = true;

                _logger.LogInformation("Anchored {ArtifactType} {ArtifactId} to KoreChain, tx: {TxHash}", 
                    payload.ArtifactType, payload.ArtifactId, receipt.TransactionHash);
            }
            else
            {
                receipt.Success = false;
                receipt.ErrorMessage = $"HTTP {response.StatusCode}: {await response.Content.ReadAsStringAsync(cancellationToken)}";
                _logger.LogError("Failed to anchor {ArtifactType} {ArtifactId}: {Error}", 
                    payload.ArtifactType, payload.ArtifactId, receipt.ErrorMessage);
            }
        }
        catch (Exception ex)
        {
            receipt.Success = false;
            receipt.ErrorMessage = ex.Message;
            _logger.LogError(ex, "Exception anchoring {ArtifactType} {ArtifactId}", 
                payload.ArtifactType, payload.ArtifactId);
        }

        return receipt;
    }

    private async Task EnsureBearerTokenAsync(CancellationToken cancellationToken)
    {
        if (string.IsNullOrEmpty(_bearerToken))
        {
            try
            {
                var secret = await _secretClient.GetSecretAsync("jwt-api-key", cancellationToken: cancellationToken);
                _bearerToken = secret.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to retrieve KoreChain bearer token from Key Vault");
                _bearerToken = string.Empty;
            }
        }
    }
}

public class AnchorPayload
{
    public string ArtifactType { get; set; } = string.Empty;
    public string ArtifactId { get; set; } = string.Empty;
    public string Hash { get; set; } = string.Empty;
    public Dictionary<string, string> Metadata { get; set; } = new();
}
