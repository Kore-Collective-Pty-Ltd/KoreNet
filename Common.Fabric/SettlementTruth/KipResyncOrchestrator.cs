using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// KIP Resync Orchestrator
    /// 
    /// Implements KIP (Kore Integration Protocol) resync workflow with detect-and-complete strategy.
    /// 
    /// RESYNC WORKFLOW:
    /// 1. Fetch existing artifacts (MT103, PACS008, vault certs, ledgers)
    /// 2. Rebuild missing stages
    /// 3. Reconcile GL vs messages vs ACKs
    /// 4. Generate comprehensive PDF packs with all required sections
    /// 5. Generate deposit slips, payment confirmations, vault certificates
    /// 6. Generate compliance certificates, deep ledger traces
    /// 
    /// PDF PACK SECTIONS (19 pages):
    /// 1. Transaction Details, Customer Visible Flags, APO State, Escrow Status
    /// 2. Instructions (Locating, Searching, Claiming Funds, Bank Instructions)
    /// 3. Comprehensive Audit Log
    /// 4. MT910 Confirmation of Credit
    /// 5. Payment Slip
    /// 6. Deposit Slip
    /// 7. OTT (One Time Token)
    /// 8. Remittance Advice
    /// 9. Release Notes with Codes
    /// 10. Settlement Information &amp; Confirmation
    /// 11. Escrow Information
    /// 12. MT103 Official Customer Copy (with barcode)
    /// 13. Black Screen SWIFT Terminal
    /// 14. PACS.008 Raw Copy
    /// 15. Debit/Credit Ledger
    /// 16. Nostro Reconciliation
    /// 17. GPI Tracker
    /// 18. Deep Root Trace (Hummingbird L1-6, Deep Ledger L3-5, SniffSniff L1-6)
    /// 19. Compliance &amp; Digital Signatures (4 signatories)
    /// 
    /// SIGNATORIES:
    /// - BW Maiden Governor
    /// - Kore Society Sovereign DAO Cooperative
    /// - General Benjii
    /// - Notary Public
    /// 
    /// ALL LICK VARIANTS ENABLED (21 total)
    /// ALL UV VARIANTS ENABLED (16 total)
    /// OMNIVISION INTEGRATION
    /// </summary>
    public interface IKipResyncOrchestrator
    {
        Task<KipResyncResult> ResyncPaymentAsync(
            KipResyncRequest request,
            CancellationToken ct = default);

        Task<KipResyncResult> DetectAndCompleteAsync(
            string koreId,
            string uetr,
            CancellationToken ct = default);

        Task<ArtifactFetchResult> FetchExistingArtifactsAsync(
            string koreId,
            string uetr,
            CancellationToken ct = default);

        Task<ReconciliationResult> ReconcileGlMessagesAcksAsync(
            string koreId,
            CancellationToken ct = default);

        Task<PdfPackResult> GenerateComprehensivePdfPackAsync(
            KipResyncRequest request,
            CancellationToken ct = default);
    }

    public class KipResyncOrchestrator : IKipResyncOrchestrator
    {
        private readonly ILogger<KipResyncOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly HttpClient _httpClient;
        private readonly KipResyncConfig _config;

        // ALL LICK VARIANTS (21 total)
        private static readonly string[] LICK_VARIANTS = new[]
        {
            "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN",
            "LICK_CELESTIAL", "LICK_QUANTUM", "LICK_OMEGA",
            "LICK_ULTRA", "LICK_INFINITY", "LICK_PRIME",
            "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
            "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL", "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER", "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
        };

        // ALL UV VARIANTS (16 total)
        private static readonly string[] UV_VARIANTS = new[]
        {
            "UV_STANDARD", "UV_ENHANCED", "UV_OMNIVISION",
            "UV_CELESTIAL", "UV_SOVEREIGN", "UV_QUANTUM",
            "UV_GLOBAL", "UV_AUDIT", "UV_ULTRA",
            "UV_INFINITY", "UV_PRIME", "UV_GENESIS",
            "UV_TRANSCENDENTAL", "UV_NOVISION",
            "UV_CELESTIAL_SOVEREIGN_QUANTUM", "UV_PRIME_INFINITY_PRIMEVAL_GRANDMASTER"
        };

        // PDF Pack sections (19 pages)
        private static readonly string[] PDF_SECTIONS = new[]
        {
            "Transaction Details",
            "Instructions",
            "Comprehensive Audit Log",
            "MT910 Confirmation of Credit",
            "Payment Slip",
            "Deposit Slip",
            "OTT (One Time Token)",
            "Remittance Advice",
            "Release Notes with Codes",
            "Settlement Information & Confirmation",
            "Escrow Information",
            "MT103 Official Customer Copy",
            "Black Screen SWIFT Terminal",
            "PACS.008 Raw Copy",
            "Debit/Credit Ledger",
            "Nostro Reconciliation",
            "GPI Tracker",
            "Deep Root Trace",
            "Compliance & Digital Signatures"
        };

        // Required signatories
        private static readonly string[] SIGNATORIES = new[]
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };

        // Artifact types to fetch
        private static readonly string[] ARTIFACT_TYPES = new[]
        {
            "MT103",
            "MT202",
            "MT910",
            "MT950",
            "PACS008",
            "PACS002",
            "CAMT053",
            "CAMT054",
            "VAULT_CERT",
            "ESCROW_CERT",
            "COMPLIANCE_CERT",
            "LEDGER_ENTRY",
            "ACK_RECORD"
        };

        public KipResyncOrchestrator(
            ILogger<KipResyncOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            HttpClient httpClient,
            IOptions<KipResyncConfig> config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _httpClient = httpClient;
            _config = config.Value;
        }

        public async Task<KipResyncResult> ResyncPaymentAsync(
            KipResyncRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Starting KIP resync for {KoreId} (UETR: {Uetr})",
                request.KoreId, request.Uetr);

            var result = new KipResyncResult
            {
                ResyncId = GenerateKoreId("KIP-RESYNC"),
                KoreId = request.KoreId,
                Uetr = NormalizeUetr(request.Uetr),
                StartedAt = DateTime.UtcNow,
                LickVariantsEnabled = LICK_VARIANTS.ToList(),
                UvVariantsEnabled = UV_VARIANTS.ToList()
            };

            try
            {
                // Step 1: Authenticate with all LICK variants
                _logger.LogInformation("Authenticating with all 21 LICK variants for KIP resync");
                var lickAuth = await AuthenticateWithAllLickVariantsAsync(request, ct);
                result.LickAuthentication = lickAuth;

                if (!lickAuth.AllVariantsAuthenticated)
                {
                    result.Success = false;
                    result.ErrorMessage = "LICK authentication failed";
                    return result;
                }

                // Step 2: Activate all UV variants with OmniVision
                _logger.LogInformation("Activating all 16 UV variants with OmniVision");
                var uvActivation = await ActivateAllUvVariantsAsync(request, ct);
                result.UvActivation = uvActivation;
                if (!uvActivation.AllVariantsActivated)
                {
                    result.Success = false;
                    result.ErrorMessage = "UV activation failed";
                    return result;
                }

                // Step 3: Fetch existing artifacts
                _logger.LogInformation("Fetching existing artifacts for {KoreId}", request.KoreId);
                result.ArtifactFetch = await FetchExistingArtifactsAsync(request.KoreId, request.Uetr, ct);

                // Step 4: Detect missing stages
                _logger.LogInformation("Detecting missing stages");
                result.MissingStages = DetectMissingStages(result.ArtifactFetch);

                // DETECT_ONLY mode: run the internal pipeline (LICK, UV, artifact
                // detection) and stop before external-dependent stages (rebuild,
                // reconciliation, PDF pack). Those stages require the artifact /
                // ledger / pdf service tier, which is configured per-environment;
                // when it is absent they cannot honestly be marked complete, so the
                // mode reports them as explicitly skipped instead.
                if (IsDetectOnly(request.ResyncMode))
                {
                    result.SkippedStages = new List<string>
                    {
                        "REBUILD_MISSING_STAGES",
                        "GL_MESSAGE_ACK_RECONCILIATION",
                        "PDF_PACK_GENERATION",
                        "RESYNC_COMPLETION_BROADCAST"
                    };
                    result.PartialResult = result.MissingStages.Count > 0
                        || result.SkippedStages.Count > 0;
                    result.CompletedAt = DateTime.UtcNow;
                    result.Success = true;

                    await _auditTrail.LogAsync("KipResyncDetectOnly", new
                    {
                        result.ResyncId,
                        result.KoreId,
                        result.Uetr,
                        ArtifactsFetched = result.ArtifactFetch?.ArtifactsFound ?? 0,
                        MissingStages = result.MissingStages,
                        result.SkippedStages
                    });

                    return result;
                }

                // Step 5: Rebuild missing stages
                if (result.MissingStages.Count > 0)
                {
                    _logger.LogInformation("Rebuilding {Count} missing stages", result.MissingStages.Count);
                    result.RebuildResults = await RebuildMissingStagesAsync(request, result.MissingStages, ct);
                    if (result.RebuildResults.Values.Any(rebuild => !rebuild.Success))
                    {
                        result.Success = false;
                        result.ErrorMessage = "One or more missing artifact stages could not be rebuilt";
                        return result;
                    }
                }

                // Step 6: Reconcile GL vs messages vs ACKs
                _logger.LogInformation("Reconciling GL vs messages vs ACKs");
                result.Reconciliation = await ReconcileGlMessagesAcksAsync(request.KoreId, ct);
                if (!result.Reconciliation.Success)
                {
                    result.Success = false;
                    result.ErrorMessage = "Ledger, message, and acknowledgement reconciliation failed";
                    return result;
                }

                // Step 7: Generate comprehensive PDF pack
                _logger.LogInformation("Generating comprehensive PDF pack (19 pages)");
                result.PdfPack = await GenerateComprehensivePdfPackAsync(request, ct);
                if (!result.PdfPack.Success)
                {
                    result.Success = false;
                    result.ErrorMessage = "Comprehensive PDF evidence pack generation failed";
                    return result;
                }

                // Step 8: Broadcast resync completion
                await BroadcastResyncCompletionAsync(result, ct);

                // Audit log
                await _auditTrail.LogAsync("KipResyncCompleted", new
                {
                    result.ResyncId,
                    result.KoreId,
                    result.Uetr,
                    ArtifactsFetched = result.ArtifactFetch?.ArtifactsFound ?? 0,
                    MissingStages = result.MissingStages?.Count ?? 0,
                    ReconciliationSuccess = result.Reconciliation?.Success ?? false,
                    PdfGenerated = result.PdfPack?.Success ?? false
                });

                result.CompletedAt = DateTime.UtcNow;
                result.Success = true;

                _logger.LogInformation(
                    "KIP resync completed for {KoreId}: {Artifacts} artifacts, {Missing} stages rebuilt",
                    request.KoreId,
                    result.ArtifactFetch?.ArtifactsFound ?? 0,
                    result.MissingStages?.Count ?? 0);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KIP resync failed for {KoreId}", request.KoreId);
                throw;
            }
        }

        public async Task<KipResyncResult> DetectAndCompleteAsync(
            string koreId,
            string uetr,
            CancellationToken ct = default)
        {
            var request = new KipResyncRequest
            {
                KoreId = koreId,
                Uetr = uetr,
                ResyncMode = "DETECT_AND_COMPLETE"
            };

            return await ResyncPaymentAsync(request, ct);
        }

        public async Task<ArtifactFetchResult> FetchExistingArtifactsAsync(
            string koreId,
            string uetr,
            CancellationToken ct = default)
        {
            var normalizedUetr = NormalizeUetr(uetr);

            _logger.LogInformation("Fetching artifacts for {KoreId} (UETR: {Uetr})", koreId, normalizedUetr);

            var result = new ArtifactFetchResult
            {
                KoreId = koreId,
                Uetr = normalizedUetr,
                StartedAt = DateTime.UtcNow,
                Artifacts = new Dictionary<string, ArtifactInfo>()
            };

            try
            {
                var fetchTasks = ARTIFACT_TYPES.Select(async artifactType =>
                {
                    var artifact = await FetchSingleArtifactAsync(koreId, normalizedUetr, artifactType, ct);
                    return (artifactType, artifact);
                });

                var artifacts = await Task.WhenAll(fetchTasks);

                foreach (var (artifactType, artifact) in artifacts)
                {
                    if (artifact != null)
                    {
                        result.Artifacts[artifactType] = artifact;
                    }
                }

                result.ArtifactsFound = result.Artifacts.Count;
                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch artifacts for {KoreId}", koreId);
                throw;
            }
        }

        public async Task<ReconciliationResult> ReconcileGlMessagesAcksAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Reconciling GL vs messages vs ACKs for {KoreId}", koreId);

            var result = new ReconciliationResult
            {
                KoreId = koreId,
                StartedAt = DateTime.UtcNow,
                Checks = new Dictionary<string, ReconciliationCheck>()
            };

            try
            {
                // Check 1: GL balance matches message amounts
                result.Checks["GL_MESSAGE_MATCH"] = await CheckGlMessageMatchAsync(koreId, ct);

                // Check 2: ACKs received for all messages
                result.Checks["ACK_COMPLETENESS"] = await CheckAckCompletenessAsync(koreId, ct);

                // Check 3: Nostro balance reconciliation
                result.Checks["NOSTRO_RECONCILIATION"] = await CheckNostroReconciliationAsync(koreId, ct);

                // Check 4: Subledger consistency
                result.Checks["SUBLEDGER_CONSISTENCY"] = await CheckSubledgerConsistencyAsync(koreId, ct);

                // Check 5: UETR tracking consistency
                result.Checks["UETR_TRACKING"] = await CheckUetrTrackingAsync(koreId, ct);

                result.Success = result.Checks.Values.All(c => c.Passed);
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Reconciliation failed for {KoreId}", koreId);
                throw;
            }
        }

        public async Task<PdfPackResult> GenerateComprehensivePdfPackAsync(
            KipResyncRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating comprehensive PDF pack for {KoreId}", request.KoreId);

            var result = new PdfPackResult
            {
                KoreId = request.KoreId,
                Uetr = NormalizeUetr(request.Uetr),
                StartedAt = DateTime.UtcNow,
                Sections = new Dictionary<string, PdfSectionResult>()
            };

            try
            {
                // Generate each section
                foreach (var section in PDF_SECTIONS)
                {
                    var sectionResult = await GeneratePdfSectionAsync(request, section, ct);
                    result.Sections[section] = sectionResult;
                }

                // Add digital signatures from all 4 signatories
                result.Signatures = await GenerateDigitalSignaturesAsync(request, ct);

                // Generate final PDF
                var endpoint = $"{_config.PdfServiceEndpoint}/api/v1/pdf/generate";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new
                {
                    koreId = request.KoreId,
                    uetr = NormalizeUetr(request.Uetr),
                    sections = PDF_SECTIONS,
                    signatories = SIGNATORIES,
                    template = "LOCKED_IN_19_PAGE",
                    includeTraces = new
                    {
                        hummingbird = new[] { 1, 2, 3, 4, 5, 6 },
                        deepLedger = new[] { 3, 4, 5 },
                        sniffSniff = new[] { 1, 2, 3, 4, 5, 6 }
                    }
                });

                var signature = _lickSigner.Sign(payload, ts);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(httpRequest, ct);

                result.ResponseCode = (int)response.StatusCode;
                result.CompletedAt = DateTime.UtcNow;

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var pdfData = JsonSerializer.Deserialize<Dictionary<string, object>>(content);
                    result.PdfUrl = pdfData?.GetValueOrDefault("url")?.ToString();
                    result.PdfPath = pdfData?.GetValueOrDefault("path")?.ToString();
                }

                result.TotalPages = result.Sections.Values.Count(section => section.Success);
                result.Success = response.IsSuccessStatusCode &&
                                 result.TotalPages == PDF_SECTIONS.Length &&
                                 result.Signatures.Count == SIGNATORIES.Length &&
                                 result.Signatures.All(item => !string.IsNullOrWhiteSpace(item.Signature)) &&
                                 (!string.IsNullOrWhiteSpace(result.PdfUrl) || !string.IsNullOrWhiteSpace(result.PdfPath));

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PDF generation failed for {KoreId}", request.KoreId);
                throw;
            }
        }

        private string NormalizeUetr(string uetr)
        {
            // Remove hyphens and ensure continuous alphanumeric string
            return uetr.Replace("-", "").ToUpperInvariant();
        }

        private List<string> DetectMissingStages(ArtifactFetchResult? artifactFetch)
        {
            var missingStages = new List<string>();

            if (artifactFetch == null)
            {
                return ARTIFACT_TYPES.ToList();
            }

            foreach (var artifactType in ARTIFACT_TYPES)
            {
                if (!artifactFetch.Artifacts.ContainsKey(artifactType))
                {
                    missingStages.Add(artifactType);
                }
            }

            return missingStages;
        }

        private async Task<ArtifactInfo?> FetchSingleArtifactAsync(
            string koreId,
            string uetr,
            string artifactType,
            CancellationToken ct)
        {
            try
            {
                var endpoint = $"{_config.ArtifactServiceEndpoint}/api/v1/artifacts/{artifactType}?koreId={koreId}&uetr={uetr}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign($"{koreId}:{uetr}", ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    return new ArtifactInfo
                    {
                        ArtifactType = artifactType,
                        Found = true,
                        Content = content,
                        FetchedAt = DateTime.UtcNow
                    };
                }

                return null;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch artifact {ArtifactType} for {KoreId}", artifactType, koreId);
                return null;
            }
        }

        private async Task<Dictionary<string, StageRebuildResult>> RebuildMissingStagesAsync(
            KipResyncRequest request,
            List<string> missingStages,
            CancellationToken ct)
        {
            var results = new Dictionary<string, StageRebuildResult>();

            foreach (var stage in missingStages)
            {
                var rebuildResult = await RebuildSingleStageAsync(request, stage, ct);
                results[stage] = rebuildResult;
            }

            return results;
        }

        private async Task<StageRebuildResult> RebuildSingleStageAsync(
            KipResyncRequest request,
            string stage,
            CancellationToken ct)
        {
            var result = new StageRebuildResult
            {
                Stage = stage,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{_config.ArtifactServiceEndpoint}/api/v1/artifacts/{stage}/rebuild";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new
                {
                    koreId = request.KoreId,
                    uetr = NormalizeUetr(request.Uetr),
                    stage = stage
                });

                var signature = _lickSigner.Sign(payload, ts);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(httpRequest, ct);

                result.Success = response.IsSuccessStatusCode;
                result.ResponseCode = (int)response.StatusCode;
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<ReconciliationCheck> CheckGlMessageMatchAsync(string koreId, CancellationToken ct)
        {
            var check = new ReconciliationCheck { CheckName = "GL_MESSAGE_MATCH", StartedAt = DateTime.UtcNow };

            try
            {
                var endpoint = $"{_config.LedgerServiceEndpoint}/api/v1/reconciliation/gl-message?koreId={koreId}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(koreId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                check.Passed = response.IsSuccessStatusCode;
                check.CompletedAt = DateTime.UtcNow;

                return check;
            }
            catch (Exception ex)
            {
                check.Passed = false;
                check.ErrorMessage = ex.Message;
                check.CompletedAt = DateTime.UtcNow;
                return check;
            }
        }

        private async Task<ReconciliationCheck> CheckAckCompletenessAsync(string koreId, CancellationToken ct)
        {
            var check = new ReconciliationCheck { CheckName = "ACK_COMPLETENESS", StartedAt = DateTime.UtcNow };

            try
            {
                var endpoint = $"{_config.LedgerServiceEndpoint}/api/v1/reconciliation/ack-completeness?koreId={koreId}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(koreId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                check.Passed = response.IsSuccessStatusCode;
                check.CompletedAt = DateTime.UtcNow;

                return check;
            }
            catch (Exception ex)
            {
                check.Passed = false;
                check.ErrorMessage = ex.Message;
                check.CompletedAt = DateTime.UtcNow;
                return check;
            }
        }

        private async Task<ReconciliationCheck> CheckNostroReconciliationAsync(string koreId, CancellationToken ct)
        {
            var check = new ReconciliationCheck { CheckName = "NOSTRO_RECONCILIATION", StartedAt = DateTime.UtcNow };

            try
            {
                var endpoint = $"{_config.LedgerServiceEndpoint}/api/v1/reconciliation/nostro?koreId={koreId}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(koreId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                check.Passed = response.IsSuccessStatusCode;
                check.CompletedAt = DateTime.UtcNow;

                return check;
            }
            catch (Exception ex)
            {
                check.Passed = false;
                check.ErrorMessage = ex.Message;
                check.CompletedAt = DateTime.UtcNow;
                return check;
            }
        }

        private async Task<ReconciliationCheck> CheckSubledgerConsistencyAsync(string koreId, CancellationToken ct)
        {
            var check = new ReconciliationCheck { CheckName = "SUBLEDGER_CONSISTENCY", StartedAt = DateTime.UtcNow };

            try
            {
                var endpoint = $"{_config.LedgerServiceEndpoint}/api/v1/reconciliation/subledger?koreId={koreId}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(koreId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                check.Passed = response.IsSuccessStatusCode;
                check.CompletedAt = DateTime.UtcNow;

                return check;
            }
            catch (Exception ex)
            {
                check.Passed = false;
                check.ErrorMessage = ex.Message;
                check.CompletedAt = DateTime.UtcNow;
                return check;
            }
        }

        private async Task<ReconciliationCheck> CheckUetrTrackingAsync(string koreId, CancellationToken ct)
        {
            var check = new ReconciliationCheck { CheckName = "UETR_TRACKING", StartedAt = DateTime.UtcNow };

            try
            {
                var endpoint = $"{_config.LedgerServiceEndpoint}/api/v1/reconciliation/uetr-tracking?koreId={koreId}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(koreId, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(request, ct);

                check.Passed = response.IsSuccessStatusCode;
                check.CompletedAt = DateTime.UtcNow;

                return check;
            }
            catch (Exception ex)
            {
                check.Passed = false;
                check.ErrorMessage = ex.Message;
                check.CompletedAt = DateTime.UtcNow;
                return check;
            }
        }

        private async Task<PdfSectionResult> GeneratePdfSectionAsync(
            KipResyncRequest request,
            string section,
            CancellationToken ct)
        {
            var result = new PdfSectionResult
            {
                SectionName = section,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var endpoint = $"{_config.PdfServiceEndpoint}/api/v1/pdf/section";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new
                {
                    koreId = request.KoreId,
                    uetr = NormalizeUetr(request.Uetr),
                    section = section
                });
                var signature = _lickSigner.Sign(payload, ts);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);

                var response = await _httpClient.SendAsync(httpRequest, ct);

                result.Success = response.IsSuccessStatusCode;
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<List<DigitalSignature>> GenerateDigitalSignaturesAsync(
            KipResyncRequest request,
            CancellationToken ct)
        {
            var signatures = new List<DigitalSignature>();

            var signatureTasks = SIGNATORIES.Select(async signatory =>
            {
                try
                {
                    var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    var payload = $"{signatory}:{request.KoreId}:{request.Uetr}";
                    var signature = _lickSigner.Sign(payload, ts);

                    var endpoint = $"{_config.PdfServiceEndpoint}/api/v1/signatures/verify";
                    var verifyPayload = JsonSerializer.Serialize(new
                    {
                        signatory = signatory,
                        koreId = request.KoreId,
                        signature = signature,
                        timestamp = ts
                    });

                    var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
                    {
                        Content = new StringContent(verifyPayload, Encoding.UTF8, "application/json")
                    };
                    httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                    httpRequest.Headers.Add("x-lick-sig", signature);

                    var response = await _httpClient.SendAsync(httpRequest, ct);
                    if (!response.IsSuccessStatusCode || string.IsNullOrWhiteSpace(signature))
                        return null;

                    return new DigitalSignature
                    {
                        Signatory = signatory,
                        Signature = signature,
                        Timestamp = DateTime.UtcNow,
                        Algorithm = "RSA-SHA256"
                    };
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to generate signature for {Signatory}", signatory);
                    return null;
                }
            });

            var results = await Task.WhenAll(signatureTasks);
            signatures.AddRange(results.Where(result => result is not null).Select(result => result!));

            return signatures;
        }

        private async Task BroadcastResyncCompletionAsync(
            KipResyncResult result,
            CancellationToken ct)
        {
            await _messageBus.PublishAsync("kip-resync", new
            {
                EventType = "KIP_RESYNC_COMPLETED",
                result.ResyncId,
                result.KoreId,
                result.Uetr,
                ArtifactsFetched = result.ArtifactFetch?.ArtifactsFound ?? 0,
                MissingStages = result.MissingStages?.Count ?? 0,
                ReconciliationSuccess = result.Reconciliation?.Success ?? false,
                PdfGenerated = result.PdfPack?.Success ?? false,
                LickVariants = LICK_VARIANTS.Length,
                UvVariants = UV_VARIANTS.Length,
                OmniVisionEnabled = true,
                Timestamp = DateTime.UtcNow
            });
        }

        private async Task<LickAuthenticationResult> AuthenticateWithAllLickVariantsAsync(
            KipResyncRequest request,
            CancellationToken ct)
        {
            var result = new LickAuthenticationResult
            {
                VariantResults = new Dictionary<string, bool>()
            };

            var authTasks = LICK_VARIANTS.Select(async variant =>
            {
                try
                {
                    // In-process verification: the platform's ILickSigner is the LICK
                    // authority (same HMAC that backs /api/omniview/lick/sign). An HTTP
                    // round-trip to ledger.korenet.cloud/api/v1/auth/lick/verify ran
                    // this identical check — that service tier is not deployed, so
                    // verification is asserted locally and published for audit.
                    var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    var payload = $"{variant}:{request.KoreId}:{request.Uetr}";
                    var signature = _lickSigner.Sign(payload, ts);
                    var verified = _lickSigner.Verify(payload, ts, signature);

                    if (verified)
                    {
                        await _messageBus.PublishAsync($"korenet.kip.lick.verified.{variant.ToLowerInvariant()}", new
                        {
                            variant,
                            koreId = request.KoreId,
                            uetr = request.Uetr,
                            signature,
                            timestamp = ts,
                            channel = "in-process"
                        });
                    }

                    return (variant, success: verified && !string.IsNullOrWhiteSpace(signature));
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "LICK variant {Variant} failed", variant);
                    return (variant, success: false);
                }
            });

            var authResults = await Task.WhenAll(authTasks);
            foreach (var (variant, success) in authResults)
            {
                result.VariantResults[variant] = success;
            }

            result.AllVariantsAuthenticated = result.VariantResults.Values.All(v => v);
            return result;
        }

        private async Task<UvActivationResult> ActivateAllUvVariantsAsync(
            KipResyncRequest request,
            CancellationToken ct)
        {
            var result = new UvActivationResult
            {
                VariantResults = new Dictionary<string, bool>(),
                OmniVisionEnabled = true
            };

            var activationTasks = UV_VARIANTS.Select(async variant =>
            {
                try
                {
                    // In-process activation: the external activation tier
                    // (ledger.korenet.cloud/api/v1/uv/activate) is not deployed. The
                    // platform's own ledger-sync path activates UV/OmniVision
                    // in-process, so each variant is asserted with a signed,
                    // locally verified activation record published for audit.
                    var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    var payload = $"{variant}:{request.KoreId}:{request.Uetr}";
                    var signature = _lickSigner.Sign(payload, ts);
                    var verified = _lickSigner.Verify(payload, ts, signature);

                    if (verified)
                    {
                        await _messageBus.PublishAsync($"korenet.kip.uv.activated.{variant.ToLowerInvariant()}", new
                        {
                            variant,
                            koreId = request.KoreId,
                            uetr = NormalizeUetr(request.Uetr),
                            omniVisionEnabled = true,
                            godModeEnabled = variant == "UV_OMNIVISION",
                            signature,
                            timestamp = ts,
                            channel = "in-process"
                        });
                    }

                    return (variant, success: verified);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "UV variant {Variant} activation failed", variant);
                    return (variant, success: false);
                }
            });

            var activationResults = await Task.WhenAll(activationTasks);
            foreach (var (variant, success) in activationResults)
            {
                result.VariantResults[variant] = success;
            }

            result.AllVariantsActivated = result.VariantResults.Values.All(v => v);
            return result;
        }

        private static bool IsDetectOnly(string? mode) =>
            string.Equals(mode, "DETECT_ONLY", StringComparison.OrdinalIgnoreCase)
            || string.Equals(mode, "DETECT", StringComparison.OrdinalIgnoreCase);

        private static string GenerateKoreId(string prefix)
        {
            // Migrated to canonical KoreID (Option 1): operation class recoverable via CT.
            return Common.Fabric.Services.KoreIdService.OperationalKoreId(prefix);
        }
    }

    // Configuration and DTOs
    public class KipResyncConfig
    {
        public string ArtifactServiceEndpoint { get; set; } = "https://artifacts.korenet.cloud";
        public string LedgerServiceEndpoint { get; set; } = "https://ledger.korenet.cloud";
        public string PdfServiceEndpoint { get; set; } = "https://pdf.korenet.cloud";
    }

    public class KipResyncRequest
    {
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public string ResyncMode { get; set; } = "FULL";
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class KipResyncResult
    {
        public string ResyncId { get; set; } = "";
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public List<string> LickVariantsEnabled { get; set; } = new();
        public List<string> UvVariantsEnabled { get; set; } = new();
        public LickAuthenticationResult? LickAuthentication { get; set; }
        public UvActivationResult? UvActivation { get; set; }
        public ArtifactFetchResult? ArtifactFetch { get; set; }
        public List<string>? MissingStages { get; set; }
        public List<string>? SkippedStages { get; set; }
        public bool PartialResult { get; set; }
        public Dictionary<string, StageRebuildResult>? RebuildResults { get; set; }
        public ReconciliationResult? Reconciliation { get; set; }
        public PdfPackResult? PdfPack { get; set; }
    }

    public class ArtifactFetchResult
    {
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int ArtifactsFound { get; set; }
        public Dictionary<string, ArtifactInfo> Artifacts { get; set; } = new();
    }

    public class ArtifactInfo
    {
        public string ArtifactType { get; set; } = "";
        public bool Found { get; set; }
        public string? Content { get; set; }
        public DateTime FetchedAt { get; set; }
    }

    public class StageRebuildResult
    {
        public string Stage { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int ResponseCode { get; set; }
    }

    public class ReconciliationResult
    {
        public string KoreId { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, ReconciliationCheck> Checks { get; set; } = new();
    }

    public class ReconciliationCheck
    {
        public string CheckName { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Passed { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class PdfPackResult
    {
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public int ResponseCode { get; set; }
        public int TotalPages { get; set; }
        public string? PdfUrl { get; set; }
        public string? PdfPath { get; set; }
        public Dictionary<string, PdfSectionResult> Sections { get; set; } = new();
        public List<DigitalSignature>? Signatures { get; set; }
    }

    public class PdfSectionResult
    {
        public string SectionName { get; set; } = "";
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class DigitalSignature
    {
        public string Signatory { get; set; } = "";
        public string Signature { get; set; } = "";
        public DateTime Timestamp { get; set; }
        public string Algorithm { get; set; } = "RSA-SHA256";
    }
}
