using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.API.Controllers;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public class KycReferenceService : IKycReferenceService
    {
        private const string KV_URL = "https://koreconfigsa.vault.azure.net/";
        private const string KORE_ENTITY_NAME = "Kore Collective (Pty) Ltd";
        private const string KORE_ENTITY_REG = "2020/118214/07";

        private readonly IConfiguration _configuration;
        private readonly ILogger<KycReferenceService> _logger;
        private readonly SecretClient _secretClient;
        private readonly string _contentRootPath;

        public KycReferenceService(
            IConfiguration configuration,
            ILogger<KycReferenceService> logger,
            Microsoft.AspNetCore.Hosting.IWebHostEnvironment env)
        {
            _configuration = configuration;
            _logger = logger;
            _contentRootPath = env.ContentRootPath;
            _secretClient = new SecretClient(new Uri(KV_URL), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        // ─────────────────────────────────────────────────────────────────────
        // Supported institutions
        // ─────────────────────────────────────────────────────────────────────

        public Task<object> GetSupportedInstitutionsAsync(CancellationToken ct)
        {
            var institutions = new List<Dictionary<string, object?>>
            {
                new()
                {
                    ["key"]             = "WellsFargo",
                    ["name"]            = "Wells Fargo Bank N.A.",
                    ["swiftBic"]        = "WFBIUS6SXXX",
                    ["routingAba"]      = "121000248",
                    ["fedwireRouting"]  = "121000248",
                    ["chipsUid"]        = "0509",
                    ["primaryCurrency"] = "USD",
                    ["country"]         = "United States",
                    ["regulator"]       = "OCC / Federal Reserve",
                    ["clearingSystems"] = new[] { "Fedwire", "CHIPS", "ACH" },
                    ["bankAddress"]     = "420 Montgomery Street, San Francisco, CA 94104, USA",
                    ["korenetVaultId"]  = "WELLSFARGO-INST-100B",
                },
                new()
                {
                    ["key"]             = "FidelityInstitutional",
                    ["name"]            = "Fidelity Institutional (Fidelity Management & Research)",
                    ["swiftBic"]        = "FMRCZAJJXXX",
                    ["routingAba"]      = null,
                    ["fedwireRouting"]  = null,
                    ["chipsUid"]        = null,
                    ["primaryCurrency"] = "USD",
                    ["country"]         = "United States",
                    ["regulator"]       = "SEC / FINRA",
                    ["clearingSystems"] = new[] { "DTC", "NSCC", "Fedwire" },
                    ["bankAddress"]     = "245 Summer Street, Boston, MA 02210, USA",
                    ["korenetVaultId"]  = "FIDELITY-INST-Z33400122",
                },
            };

            return Task.FromResult<object>(institutions);
        }

        // ─────────────────────────────────────────────────────────────────────
        // Generate pack
        // ─────────────────────────────────────────────────────────────────────

        public async Task<KycReferencePackResult> GeneratePackAsync(
            string institution,
            CancellationToken ct)
        {
            var docId = BuildDocumentId(institution);
            _logger.LogInformation("Generating KYC reference pack {DocId} for {Institution}", docId, institution);

            var referenceData = await BuildReferenceDataAsync(institution, docId, ct);

            // Persist JSON to content-root
            var packsDir = Path.Combine(_contentRootPath, "kyc_reference_packs");
            Directory.CreateDirectory(packsDir);
            var filePath = Path.Combine(packsDir, $"{docId}.json");

            var json = JsonSerializer.Serialize(referenceData, new JsonSerializerOptions
            {
                WriteIndented = true,
                DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
            });
            await File.WriteAllTextAsync(filePath, json, Encoding.UTF8, ct);

            _logger.LogInformation("KYC reference pack persisted: {FilePath}", filePath);

            return new KycReferencePackResult
            {
                DocumentId  = docId,
                Institution = institution,
                Status      = "Complete",
                GeneratedAt = DateTime.UtcNow,
                DownloadRef = $"kyc_reference_packs/{docId}.json",
            };
        }

        // ─────────────────────────────────────────────────────────────────────
        // Status
        // ─────────────────────────────────────────────────────────────────────

        public async Task<KycReferencePackResult> GetPackStatusAsync(
            string documentId,
            CancellationToken ct)
        {
            var filePath = Path.Combine(_contentRootPath, "kyc_reference_packs", $"{documentId}.json");
            if (!File.Exists(filePath))
            {
                _logger.LogWarning("KYC reference pack not found: {DocumentId}", documentId);
                return null!;
            }

            var json = await File.ReadAllTextAsync(filePath, ct);
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;

            return new KycReferencePackResult
            {
                DocumentId  = root.TryGetProperty("document_id",  out var d) ? d.GetString()! : documentId,
                Institution = root.TryGetProperty("institution",   out var i) ? i.GetString()! : null!,
                Status      = "Complete",
                GeneratedAt = root.TryGetProperty("generated_at", out var g) && g.TryGetDateTime(out var dt) ? dt : DateTime.UtcNow,
                DownloadRef = $"kyc_reference_packs/{documentId}.json",
            };
        }

        // ─────────────────────────────────────────────────────────────────────
        // Private helpers
        // ─────────────────────────────────────────────────────────────────────

        private static string BuildDocumentId(string institution)
        {
            var ts  = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var uid = Guid.NewGuid().ToString("N")[..8].ToUpperInvariant();
            return $"KORE-KYC-{institution.ToUpperInvariant()}-{ts}-{uid}";
        }

        private async Task<Dictionary<string, object>> BuildReferenceDataAsync(
            string institution,
            string docId,
            CancellationToken ct)
        {
            var issuedAt = DateTime.UtcNow;
            var uetr     = Guid.NewGuid().ToString().ToUpperInvariant();

            // Resolve public identifiers
            var (swiftBic, routingAba, accountNumber, clearing, address, regulator, institutionFullName) =
                GetKnownIdentifiers(institution);

            // Attempt to supplement from Key Vault (non-fatal if absent)
            var kvPrefix = institution.ToUpperInvariant();
            var kvAccount = await TryGetSecretAsync($"{kvPrefix}-ACCOUNT-NUMBER", ct);
            var kvRouting = await TryGetSecretAsync($"{kvPrefix}-ROUTING-NUMBER", ct);

            if (!string.IsNullOrEmpty(kvAccount)) accountNumber = kvAccount;
            if (!string.IsNullOrEmpty(kvRouting)) routingAba    = kvRouting;

            // Build payload string for integrity hash
            var payload = $"{docId}|{institution}|{swiftBic}|{accountNumber ?? "PENDING"}|{uetr}";
            var sha256  = ComputeSha256(payload);

            var data = new Dictionary<string, object>
            {
                ["document_id"]   = docId,
                ["document_type"] = "KYC_ACCOUNT_REFERENCE_PACK",
                ["purpose"]       = "Account reference identifiers for independent verification by receiving institution.",
                ["institution"]   = institution,
                ["generated_at"]  = issuedAt,
                ["issued_by"]     = new Dictionary<string, string>
                {
                    ["name"]         = KORE_ENTITY_NAME,
                    ["registration"] = KORE_ENTITY_REG,
                    ["jurisdiction"] = "Republic of South Africa",
                    ["korenet_id"]   = "KORE-COLL-ZA-2020-118214",
                },
                ["institution_details"] = new Dictionary<string, object>
                {
                    ["name"]             = institutionFullName,
                    ["swift_bic"]        = swiftBic + "XXX",
                    ["country"]          = "United States",
                    ["regulator"]        = regulator,
                    ["clearing_systems"] = clearing,
                    ["bank_address"]     = address,
                },
                ["account_reference"] = new Dictionary<string, object?>
                {
                    ["account_name"]         = $"{KORE_ENTITY_NAME} – Institutional Treasury",
                    ["primary_currency"]     = "USD",
                    ["swift_bic_full"]       = swiftBic + "XXX",
                    ["routing_aba"]          = routingAba,
                    ["account_number"]       = accountNumber,
                    ["uetr"]                 = uetr,
                    ["note"]                 = "The recipient is responsible for independently verifying "
                                               + "the above reference identifiers directly with the stated institution.",
                },
                ["verification"] = new Dictionary<string, string>
                {
                    ["sha256_document_hash"] = sha256,
                    ["verification_endpoint"] = "POST https://api.korenet.cloud/api/v1/verify/lick",
                },
            };

            return data;
        }

        private static (string swift, string? routing, string? account,
                        string[] clearing, string address, string regulator, string fullName)
            GetKnownIdentifiers(string institution) =>
            institution switch
            {
                "WellsFargo" => (
                    "WFBIUS6S",
                    "121000248",
                    null, // retrieved from KV
                    new[] { "Fedwire", "CHIPS", "ACH" },
                    "420 Montgomery Street, San Francisco, CA 94104, USA",
                    "OCC / Federal Reserve",
                    "Wells Fargo Bank N.A."),

                "FidelityInstitutional" => (
                    "FMRCZAJJ",
                    null,
                    "Z33400122",
                    new[] { "DTC", "NSCC", "Fedwire" },
                    "245 Summer Street, Boston, MA 02210, USA",
                    "SEC / FINRA",
                    "Fidelity Institutional (Fidelity Management & Research)"),

                _ => throw new ArgumentException($"Unsupported institution: {institution}. Use 'WellsFargo' or 'FidelityInstitutional'."),
            };

        private async Task<string?> TryGetSecretAsync(string secretName, CancellationToken ct)
        {
            try
            {
                var response = await _secretClient.GetSecretAsync(secretName, cancellationToken: ct);
                return response.Value.Value;
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "KV secret {SecretName} not available: {Message}", secretName, ex.Message);
                return null;
            }
        }

        private static string ComputeSha256(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}
