using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;
using RailSync.Module.Matching;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;

namespace RailSync.Module.Evidence
{
    /// <summary>
    /// Evidence Bundle Service - Generates comprehensive audit packages for payments.
    /// Contains all matched external events, settlement confirmations, statement lines,
    /// ledger postings, matching decisions, and break history.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    public interface IEvidenceBundleService
    {
        /// <summary>Generate a complete evidence bundle for a payment</summary>
        Task<EvidenceBundleEntity> GenerateBundleAsync(
            Guid paymentId,
            string bundleType,
            CancellationToken cancellationToken = default);

        /// <summary>Update an existing evidence bundle with new evidence</summary>
        Task<EvidenceBundleEntity> UpdateBundleAsync(
            Guid bundleId,
            CancellationToken cancellationToken = default);

        /// <summary>Export bundle for audit</summary>
        Task<ExportResult> ExportForAuditAsync(
            Guid bundleId,
            string exportFormat,
            CancellationToken cancellationToken = default);

        /// <summary>Export bundle for regulator</summary>
        Task<ExportResult> ExportForRegulatorAsync(
            Guid bundleId,
            string exportFormat,
            CancellationToken cancellationToken = default);

        /// <summary>Export bundle for court discovery</summary>
        Task<ExportResult> ExportForDiscoveryAsync(
            Guid bundleId,
            string exportFormat,
            CancellationToken cancellationToken = default);

        /// <summary>Apply legal hold to a bundle</summary>
        Task<EvidenceBundleEntity> ApplyLegalHoldAsync(
            Guid bundleId,
            string reason,
            string appliedBy,
            CancellationToken cancellationToken = default);

        /// <summary>Get bundle by payment ID</summary>
        Task<EvidenceBundleEntity?> GetByPaymentIdAsync(
            Guid paymentId,
            CancellationToken cancellationToken = default);

        /// <summary>Generate timeline for a payment</summary>
        Task<List<TimelineEntry>> GenerateTimelineAsync(
            Guid paymentId,
            CancellationToken cancellationToken = default);
    }

    /// <summary>Result of bundle export</summary>
    public class ExportResult
    {
        public bool Success { get; set; }
        public string? BlobPath { get; set; }
        public long? SizeBytes { get; set; }
        public string? ExportReference { get; set; }
        public string? Hash { get; set; }
        public string? Error { get; set; }
    }

    /// <summary>Timeline entry for payment history</summary>
    public class TimelineEntry
    {
        public DateTime Timestamp { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string? Reference { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public Dictionary<string, object?>? Details { get; set; }
    }

    /// <summary>Implementation of IEvidenceBundleService</summary>
    public class EvidenceBundleService : IEvidenceBundleService
    {
        private readonly IEvidenceBundleRepository _bundleRepository;
        private readonly IPaymentRepository _paymentRepository;
        private readonly IArtifactLinkRepository _artifactLinkRepository;
        private readonly IExternalEventRepository _externalEventRepository;
        private readonly IBreakRepository _breakRepository;
        private readonly IReversalRepository _reversalRepository;
        private readonly INostroBalanceService _nostroService;
        private readonly IGLBalanceService _glService;
        private readonly ISubledgerBalanceService _subledgerService;
        private readonly IBlobStorageService _blobStorage;
        private readonly ILogger<EvidenceBundleService> _logger;

        public EvidenceBundleService(
            IEvidenceBundleRepository bundleRepository,
            IPaymentRepository paymentRepository,
            IArtifactLinkRepository artifactLinkRepository,
            IExternalEventRepository externalEventRepository,
            IBreakRepository breakRepository,
            IReversalRepository reversalRepository,
            INostroBalanceService nostroService,
            IGLBalanceService glService,
            ISubledgerBalanceService subledgerService,
            IBlobStorageService blobStorage,
            ILogger<EvidenceBundleService> logger)
        {
            _bundleRepository = bundleRepository;
            _paymentRepository = paymentRepository;
            _artifactLinkRepository = artifactLinkRepository;
            _externalEventRepository = externalEventRepository;
            _breakRepository = breakRepository;
            _reversalRepository = reversalRepository;
            _nostroService = nostroService;
            _glService = glService;
            _subledgerService = subledgerService;
            _blobStorage = blobStorage;
            _logger = logger;
        }

        public async Task<EvidenceBundleEntity> GenerateBundleAsync(
            Guid paymentId,
            string bundleType,
            CancellationToken cancellationToken = default)
        {
            var payment = await _paymentRepository.GetByIdAsync(paymentId, cancellationToken);
            if (payment == null)
            {
                throw new InvalidOperationException($"Payment not found: {paymentId}");
            }

            var now = DateTime.UtcNow;

            _logger.LogInformation(
                "Generating evidence bundle for payment {PaymentId} ({KoreId}), type: {BundleType}",
                paymentId,
                payment.KoreId,
                bundleType);

            // Collect all evidence
            var externalEvents = await CollectExternalEventsAsync(paymentId, cancellationToken);
            var artifactLinks = await _artifactLinkRepository.GetByPaymentIdAsync(paymentId, cancellationToken);
            var breaks = await _breakRepository.GetOpenBreaksAsync(
                new BreakQueryOptions { Limit = 1000 },
                cancellationToken);
            var paymentBreaks = breaks.Where(b => b.PaymentId == paymentId).ToList();
            var reversals = await _reversalRepository.GetByPaymentIdAsync(paymentId, cancellationToken);

            // Get ledger evidence
            var nostroEvidence = await _nostroService.GetTransactionEvidenceAsync(
                payment.NostroAccountRef, paymentId, cancellationToken);
            var glEvidence = await _glService.GetPostingEvidenceAsync(
                payment.GlAccountRef, paymentId, cancellationToken);
            var subledgerEvidence = await _subledgerService.GetPostingEvidenceAsync(
                payment.SubledgerAccountRef, paymentId, cancellationToken);

            // Generate timeline
            var timeline = await GenerateTimelineAsync(paymentId, cancellationToken);

            // Build matching decisions
            var matchingDecisions = artifactLinks.Select(link => new
            {
                external_event_id = link.ExternalEventId,
                payment_id = link.PaymentId,
                match_strength = link.MatchStrength,
                match_reason = link.MatchReason,
                confidence_score = link.ConfidenceScore,
                matching_tier = link.MatchingTier,
                is_manual = link.IsManual,
                verified = link.Verified,
                created_at = link.CreatedAt
            }).ToList();

            // Build break history
            var breakHistory = paymentBreaks.Select(b => new
            {
                break_id = b.BreakId,
                break_type = b.BreakType,
                severity = b.Severity,
                status = b.Status,
                owner_queue = b.OwnerQueue,
                opened_at = b.OpenedAt,
                resolved_at = b.ResolvedAt,
                resolution_type = b.ResolutionType,
                resolution_notes = b.ResolutionNotes
            }).ToList();

            // Build summary
            var summary = new
            {
                payment_id = payment.Id,
                kore_id = payment.KoreId,
                uetr = payment.Uetr?.ToString("N"), // No hyphens per KoreNet requirements
                direction = payment.Direction,
                corridor = payment.Corridor,
                amount = payment.ExpectedNetAmount,
                currency = payment.Currency,
                rail = payment.Rail,
                rail_sync_state = payment.RailSyncState,
                finality_state = payment.FinalityState,
                economic_finality = payment.EconomicFinality,
                external_events_count = externalEvents.Count,
                artifact_links_count = artifactLinks.Count,
                breaks_count = paymentBreaks.Count,
                reversals_count = reversals.Count,
                has_nostro_evidence = nostroEvidence != null,
                has_gl_evidence = glEvidence != null,
                has_subledger_evidence = subledgerEvidence != null,
                generated_at = now
            };

            // Create bundle entity
            var bundle = new EvidenceBundleEntity
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                BundleId = GenerateBundleId(now),
                PaymentId = paymentId,
                KoreId = payment.KoreId,
                BundleType = bundleType,
                Status = EvidenceBundleStatus.BUILDING,
                ExternalEventsJson = JsonSerializer.Serialize(externalEvents.Select(e => new
                {
                    id = e.Id,
                    external_event_id = e.ExternalEventId,
                    source = e.Source,
                    event_type = e.EventType,
                    received_at = e.ReceivedAt,
                    amount = e.Amount,
                    currency = e.Currency,
                    uetr = e.Uetr?.ToString("N"),
                    transaction_reference = e.TransactionReference
                })),
                SettlementConfirmationsJson = nostroEvidence != null
                    ? JsonSerializer.Serialize(new[] { nostroEvidence })
                    : null,
                StatementLinesJson = null, // Would be populated from statement service
                GlPostingsJson = glEvidence != null
                    ? JsonSerializer.Serialize(new[] { glEvidence })
                    : null,
                SubledgerPostingsJson = subledgerEvidence != null
                    ? JsonSerializer.Serialize(new[] { subledgerEvidence })
                    : null,
                MatchingDecisionsJson = JsonSerializer.Serialize(matchingDecisions),
                BreakHistoryJson = JsonSerializer.Serialize(breakHistory),
                StateTransitionsJson = JsonSerializer.Serialize(new[]
                {
                    new
                    {
                        timestamp = payment.RailSyncStateEnteredAt,
                        from_state = payment.PreviousRailSyncState,
                        to_state = payment.RailSyncState
                    }
                }),
                ReversalsJson = reversals.Any()
                    ? JsonSerializer.Serialize(reversals.Select(r => new
                    {
                        reversal_id = r.ReversalId,
                        reversal_type = r.ReversalType,
                        status = r.Status,
                        original_amount = r.OriginalAmount,
                        recovered_amount = r.RecoveredAmount,
                        recovery_confirmed = r.RecoveryConfirmed,
                        created_at = r.CreatedAt
                    }))
                    : null,
                TimelineJson = JsonSerializer.Serialize(timeline),
                SummaryJson = JsonSerializer.Serialize(summary),
                ArtifactCount = externalEvents.Count + artifactLinks.Count + paymentBreaks.Count + reversals.Count,
                RetentionDays = 2555, // 7 years default
                ExpiresAt = now.AddDays(2555),
                CreatedAt = now,
                CreatedBy = "EVIDENCE_BUNDLE_SERVICE"
            };

            // Compute bundle hash
            bundle.BundleHash = ComputeBundleHash(bundle);
            bundle.Status = EvidenceBundleStatus.COMPLETE;

            await _bundleRepository.AddAsync(bundle, cancellationToken);

            _logger.LogInformation(
                "Evidence bundle generated: {BundleId} for payment {PaymentId}, artifacts: {ArtifactCount}",
                bundle.BundleId,
                paymentId,
                bundle.ArtifactCount);

            return bundle;
        }

        public async Task<EvidenceBundleEntity> UpdateBundleAsync(
            Guid bundleId,
            CancellationToken cancellationToken = default)
        {
            var bundle = await _bundleRepository.GetByIdAsync(bundleId, cancellationToken);
            if (bundle == null)
            {
                throw new InvalidOperationException($"Bundle not found: {bundleId}");
            }

            // Regenerate bundle with latest evidence
            var newBundle = await GenerateBundleAsync(bundle.PaymentId, bundle.BundleType, cancellationToken);

            // Update existing bundle
            bundle.ExternalEventsJson = newBundle.ExternalEventsJson;
            bundle.SettlementConfirmationsJson = newBundle.SettlementConfirmationsJson;
            bundle.StatementLinesJson = newBundle.StatementLinesJson;
            bundle.GlPostingsJson = newBundle.GlPostingsJson;
            bundle.SubledgerPostingsJson = newBundle.SubledgerPostingsJson;
            bundle.MatchingDecisionsJson = newBundle.MatchingDecisionsJson;
            bundle.BreakHistoryJson = newBundle.BreakHistoryJson;
            bundle.StateTransitionsJson = newBundle.StateTransitionsJson;
            bundle.ReversalsJson = newBundle.ReversalsJson;
            bundle.TimelineJson = newBundle.TimelineJson;
            bundle.SummaryJson = newBundle.SummaryJson;
            bundle.ArtifactCount = newBundle.ArtifactCount;
            bundle.BundleHash = ComputeBundleHash(bundle);
            bundle.UpdatedAt = DateTime.UtcNow;

            await _bundleRepository.UpdateAsync(bundle, cancellationToken);

            // Delete the temporary new bundle
            await _bundleRepository.DeleteAsync(newBundle.Id, cancellationToken);

            return bundle;
        }

        public async Task<ExportResult> ExportForAuditAsync(
            Guid bundleId,
            string exportFormat,
            CancellationToken cancellationToken = default)
        {
            return await ExportBundleAsync(bundleId, "audit", exportFormat, cancellationToken);
        }

        public async Task<ExportResult> ExportForRegulatorAsync(
            Guid bundleId,
            string exportFormat,
            CancellationToken cancellationToken = default)
        {
            return await ExportBundleAsync(bundleId, "regulator", exportFormat, cancellationToken);
        }

        public async Task<ExportResult> ExportForDiscoveryAsync(
            Guid bundleId,
            string exportFormat,
            CancellationToken cancellationToken = default)
        {
            return await ExportBundleAsync(bundleId, "discovery", exportFormat, cancellationToken);
        }

        private async Task<ExportResult> ExportBundleAsync(
            Guid bundleId,
            string exportType,
            string exportFormat,
            CancellationToken cancellationToken)
        {
            var bundle = await _bundleRepository.GetByIdAsync(bundleId, cancellationToken);
            if (bundle == null)
            {
                return new ExportResult { Success = false, Error = "Bundle not found" };
            }

            var now = DateTime.UtcNow;
            var exportReference = $"EXP-{exportType.ToUpper()}-{now:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8)}";

            try
            {
                // Serialize bundle to JSON
                var bundleContent = JsonSerializer.Serialize(new
                {
                    bundle_id = bundle.BundleId,
                    payment_id = bundle.PaymentId,
                    kore_id = bundle.KoreId,
                    bundle_type = bundle.BundleType,
                    export_type = exportType,
                    export_reference = exportReference,
                    exported_at = now,
                    bundle_hash = bundle.BundleHash,
                    external_events = JsonSerializer.Deserialize<object>(bundle.ExternalEventsJson ?? "[]"),
                    settlement_confirmations = bundle.SettlementConfirmationsJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.SettlementConfirmationsJson)
                        : null,
                    gl_postings = bundle.GlPostingsJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.GlPostingsJson)
                        : null,
                    subledger_postings = bundle.SubledgerPostingsJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.SubledgerPostingsJson)
                        : null,
                    matching_decisions = bundle.MatchingDecisionsJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.MatchingDecisionsJson)
                        : null,
                    break_history = bundle.BreakHistoryJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.BreakHistoryJson)
                        : null,
                    reversals = bundle.ReversalsJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.ReversalsJson)
                        : null,
                    timeline = bundle.TimelineJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.TimelineJson)
                        : null,
                    summary = bundle.SummaryJson != null
                        ? JsonSerializer.Deserialize<object>(bundle.SummaryJson)
                        : null
                }, new JsonSerializerOptions { WriteIndented = true });

                var contentBytes = Encoding.UTF8.GetBytes(bundleContent);
                var contentHash = ComputeHash(contentBytes);

                // Upload to blob storage
                var blobPath = $"evidence-bundles/{exportType}/{bundle.KoreId}/{exportReference}.json";
                await _blobStorage.UploadAsync(blobPath, contentBytes, cancellationToken);

                // Update bundle with export info
                switch (exportType)
                {
                    case "audit":
                        bundle.ExportedForAudit = true;
                        bundle.ExportedForAuditAt = now;
                        bundle.AuditExportRef = exportReference;
                        break;
                    case "regulator":
                        bundle.ExportedForRegulator = true;
                        bundle.ExportedForRegulatorAt = now;
                        bundle.RegulatorExportRef = exportReference;
                        break;
                    case "discovery":
                        bundle.ExportedForDiscovery = true;
                        bundle.ExportedForDiscoveryAt = now;
                        bundle.DiscoveryExportRef = exportReference;
                        break;
                }

                bundle.BlobPath = blobPath;
                bundle.BlobSizeBytes = contentBytes.Length;
                bundle.ExportFormat = exportFormat;
                bundle.Status = EvidenceBundleStatus.EXPORTED;
                bundle.UpdatedAt = now;

                await _bundleRepository.UpdateAsync(bundle, cancellationToken);

                _logger.LogInformation(
                    "Evidence bundle exported: {BundleId} for {ExportType}, reference: {ExportReference}",
                    bundle.BundleId,
                    exportType,
                    exportReference);

                return new ExportResult
                {
                    Success = true,
                    BlobPath = blobPath,
                    SizeBytes = contentBytes.Length,
                    ExportReference = exportReference,
                    Hash = contentHash
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exporting bundle {BundleId} for {ExportType}", bundleId, exportType);
                return new ExportResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<EvidenceBundleEntity> ApplyLegalHoldAsync(
            Guid bundleId,
            string reason,
            string appliedBy,
            CancellationToken cancellationToken = default)
        {
            var bundle = await _bundleRepository.GetByIdAsync(bundleId, cancellationToken);
            if (bundle == null)
            {
                throw new InvalidOperationException($"Bundle not found: {bundleId}");
            }

            var now = DateTime.UtcNow;

            bundle.LegalHold = true;
            bundle.LegalHoldAt = now;
            bundle.LegalHoldReason = reason;
            bundle.Status = EvidenceBundleStatus.LEGAL_HOLD;
            bundle.ExpiresAt = null; // Remove expiration
            bundle.UpdatedAt = now;

            await _bundleRepository.UpdateAsync(bundle, cancellationToken);

            _logger.LogWarning(
                "Legal hold applied to bundle {BundleId} by {AppliedBy}: {Reason}",
                bundle.BundleId,
                appliedBy,
                reason);

            return bundle;
        }

        public async Task<EvidenceBundleEntity?> GetByPaymentIdAsync(
            Guid paymentId,
            CancellationToken cancellationToken = default)
        {
            return await _bundleRepository.GetByPaymentIdAsync(paymentId, cancellationToken);
        }

        public async Task<List<TimelineEntry>> GenerateTimelineAsync(
            Guid paymentId,
            CancellationToken cancellationToken = default)
        {
            var timeline = new List<TimelineEntry>();

            // Get payment
            var payment = await _paymentRepository.GetByIdAsync(paymentId, cancellationToken);
            if (payment != null)
            {
                timeline.Add(new TimelineEntry
                {
                    Timestamp = payment.CreatedAt,
                    EventType = "PAYMENT_CREATED",
                    Source = "KORENET",
                    Description = $"Payment created: {payment.KoreId}",
                    Reference = payment.KoreId,
                    Amount = payment.ExpectedGrossAmount,
                    Currency = payment.Currency,
                    Details = new Dictionary<string, object?>
                    {
                        ["direction"] = payment.Direction,
                        ["corridor"] = payment.Corridor,
                        ["rail"] = payment.Rail
                    }
                });
            }

            // Get external events
            var externalEvents = await CollectExternalEventsAsync(paymentId, cancellationToken);
            foreach (var evt in externalEvents.OrderBy(e => e.ReceivedAt))
            {
                timeline.Add(new TimelineEntry
                {
                    Timestamp = evt.ReceivedAt,
                    EventType = evt.EventType,
                    Source = evt.Source,
                    Description = $"External event received: {evt.EventType} from {evt.Source}",
                    Reference = evt.TransactionReference,
                    Amount = evt.Amount,
                    Currency = evt.Currency,
                    Details = new Dictionary<string, object?>
                    {
                        ["external_event_id"] = evt.ExternalEventId,
                        ["uetr"] = evt.Uetr?.ToString("N")
                    }
                });
            }

            // Get artifact links
            var artifactLinks = await _artifactLinkRepository.GetByPaymentIdAsync(paymentId, cancellationToken);
            foreach (var link in artifactLinks.OrderBy(l => l.CreatedAt))
            {
                timeline.Add(new TimelineEntry
                {
                    Timestamp = link.CreatedAt,
                    EventType = "ARTIFACT_MATCHED",
                    Source = "MATCHING_ENGINE",
                    Description = $"Artifact matched with {link.MatchStrength} confidence ({link.ConfidenceScore:P0})",
                    Reference = link.Id.ToString(),
                    Details = new Dictionary<string, object?>
                    {
                        ["match_strength"] = link.MatchStrength,
                        ["confidence_score"] = link.ConfidenceScore,
                        ["matching_tier"] = link.MatchingTier,
                        ["is_manual"] = link.IsManual
                    }
                });
            }

            // Get breaks
            var breaks = await _breakRepository.GetOpenBreaksAsync(
                new BreakQueryOptions { Limit = 1000 },
                cancellationToken);
            var paymentBreaks = breaks.Where(b => b.PaymentId == paymentId);
            foreach (var brk in paymentBreaks.OrderBy(b => b.OpenedAt))
            {
                timeline.Add(new TimelineEntry
                {
                    Timestamp = brk.OpenedAt,
                    EventType = "BREAK_OPENED",
                    Source = "RECONCILIATION_ENGINE",
                    Description = $"Break opened: {brk.BreakType} ({brk.Severity})",
                    Reference = brk.BreakId,
                    Amount = brk.AmountVariance,
                    Currency = brk.Currency,
                    Details = new Dictionary<string, object?>
                    {
                        ["break_type"] = brk.BreakType,
                        ["severity"] = brk.Severity,
                        ["owner_queue"] = brk.OwnerQueue
                    }
                });

                if (brk.ResolvedAt.HasValue)
                {
                    timeline.Add(new TimelineEntry
                    {
                        Timestamp = brk.ResolvedAt.Value,
                        EventType = "BREAK_RESOLVED",
                        Source = "BREAK_WORKFLOW",
                        Description = $"Break resolved: {brk.ResolutionType}",
                        Reference = brk.BreakId,
                        Details = new Dictionary<string, object?>
                        {
                            ["resolution_type"] = brk.ResolutionType,
                            ["resolved_by"] = brk.ResolvedBy
                        }
                    });
                }
            }

            // Get reversals
            var reversals = await _reversalRepository.GetByPaymentIdAsync(paymentId, cancellationToken);
            foreach (var rev in reversals.OrderBy(r => r.CreatedAt))
            {
                timeline.Add(new TimelineEntry
                {
                    Timestamp = rev.CreatedAt,
                    EventType = "REVERSAL_INITIATED",
                    Source = "REVERSAL_SERVICE",
                    Description = $"Reversal initiated: {rev.ReversalType}",
                    Reference = rev.ReversalId,
                    Amount = rev.OriginalAmount,
                    Currency = rev.Currency,
                    Details = new Dictionary<string, object?>
                    {
                        ["reversal_type"] = rev.ReversalType,
                        ["reason"] = rev.Reason,
                        ["reason_code"] = rev.ReasonCode
                    }
                });

                if (rev.RecoveryConfirmedAt.HasValue)
                {
                    timeline.Add(new TimelineEntry
                    {
                        Timestamp = rev.RecoveryConfirmedAt.Value,
                        EventType = "RECOVERY_CONFIRMED",
                        Source = "REVERSAL_SERVICE",
                        Description = $"Recovery confirmed: {rev.RecoveredAmount} {rev.Currency}",
                        Reference = rev.ReversalId,
                        Amount = rev.RecoveredAmount,
                        Currency = rev.Currency
                    });
                }
            }

            return timeline.OrderBy(t => t.Timestamp).ToList();
        }

        private async Task<List<ExternalEventEntity>> CollectExternalEventsAsync(
            Guid paymentId,
            CancellationToken cancellationToken)
        {
            // Get events linked via artifact links
            var artifactLinks = await _artifactLinkRepository.GetByPaymentIdAsync(paymentId, cancellationToken);
            var events = new List<ExternalEventEntity>();

            foreach (var link in artifactLinks)
            {
                var evt = await _externalEventRepository.GetByIdAsync(link.ExternalEventId, cancellationToken);
                if (evt != null)
                {
                    events.Add(evt);
                }
            }

            return events;
        }

        private static string GenerateBundleId(DateTime timestamp)
        {
            return $"EVB-{timestamp:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpper()}";
        }

        private static string ComputeBundleHash(EvidenceBundleEntity bundle)
        {
            var content = JsonSerializer.Serialize(new
            {
                bundle.PaymentId,
                bundle.KoreId,
                bundle.ExternalEventsJson,
                bundle.SettlementConfirmationsJson,
                bundle.GlPostingsJson,
                bundle.SubledgerPostingsJson,
                bundle.MatchingDecisionsJson,
                bundle.BreakHistoryJson,
                bundle.ReversalsJson,
                bundle.TimelineJson
            });

            return ComputeHash(Encoding.UTF8.GetBytes(content));
        }

        private static string ComputeHash(byte[] content)
        {
            var hashBytes = SHA256.HashData(content);
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }

    /// <summary>Repository interface for EvidenceBundleEntity</summary>
    public interface IEvidenceBundleRepository
    {
        Task<EvidenceBundleEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task<EvidenceBundleEntity?> GetByPaymentIdAsync(Guid paymentId, CancellationToken cancellationToken = default);
        Task AddAsync(EvidenceBundleEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(EvidenceBundleEntity entity, CancellationToken cancellationToken = default);
        Task DeleteAsync(Guid id, CancellationToken cancellationToken = default);
    }

    /// <summary>Blob storage service interface</summary>
    public interface IBlobStorageService
    {
        Task UploadAsync(string path, byte[] content, CancellationToken cancellationToken = default);
        Task<byte[]?> DownloadAsync(string path, CancellationToken cancellationToken = default);
    }
}
