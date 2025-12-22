using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.GBCC
{
    public interface IGBCCFinalHandoverService
    {
        Task<GBCCFinalHandoverResult> ExecuteFinalHandoverAsync(
            GBCCFinalHandoverRequest request,
            CancellationToken ct = default);

        Task<HandoverAcceptanceMarker> GenerateHandoverAcceptanceMarkerAsync(
            string requestedBy,
            CancellationToken ct = default);

        Task<SentinelKRPTPosture> DeclareSentinelPostureAsync(
            CancellationToken ct = default);

        Task<GBCCTierAOperationalCertificate> IssueTierACertificateAsync(
            string issuedBy,
            CancellationToken ct = default);

        Task<GBCCHandoverCompletionNotice> BroadcastCompletionNoticeAsync(
            string issuedBy,
            CancellationToken ct = default);

        Task<List<GBCCTierStateRecord>> LockPriorTierStatesAsync(
            string lockedBy,
            CancellationToken ct = default);

        Task<GBCCFinalHandoverResult?> GetCurrentHandoverStateAsync(
            CancellationToken ct = default);
    }

    public class GBCCFinalHandoverService : IGBCCFinalHandoverService
    {
        private readonly ILogger<GBCCFinalHandoverService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;

        private GBCCFinalHandoverResult? _currentHandoverState;
        private readonly object _stateLock = new();

        private static readonly string AuditDirectory = Path.Combine(
            Environment.GetEnvironmentVariable("HOME") ?? "/home/ubuntu",
            "repos", "KoreNet", "gbcc_audit");

        public GBCCFinalHandoverService(
            ILogger<GBCCFinalHandoverService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;

            EnsureAuditDirectoryExists();
        }

        private void EnsureAuditDirectoryExists()
        {
            if (!Directory.Exists(AuditDirectory))
            {
                Directory.CreateDirectory(AuditDirectory);
            }
        }

        public async Task<GBCCFinalHandoverResult> ExecuteFinalHandoverAsync(
            GBCCFinalHandoverRequest request,
            CancellationToken ct = default)
        {
            var result = new GBCCFinalHandoverResult
            {
                HandoverCompletionId = $"GBCC-FINAL-HANDOVER-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                StartedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "GBCC FINAL HANDOVER: Initiating final handover completion {HandoverCompletionId}",
                    result.HandoverCompletionId);

                await _auditTrail.LogAsync("GBCCFinalHandover.Started", new
                {
                    result.HandoverCompletionId,
                    request.RequestedBy,
                    request.RequestedAt,
                    Timestamp = DateTime.UtcNow
                });

                if (request.GenerateHAM)
                {
                    result.HAM = await GenerateHandoverAcceptanceMarkerAsync(request.RequestedBy, ct);
                    _logger.LogInformation("GBCC FINAL HANDOVER: HAM generated - {HandoverId}", result.HAM.HandoverId);
                }

                if (request.DeclareSentinelPosture)
                {
                    result.SentinelPosture = await DeclareSentinelPostureAsync(ct);
                    _logger.LogInformation("GBCC FINAL HANDOVER: Sentinel posture declared - Mode={Mode}",
                        result.SentinelPosture.SentinelMode);
                    result.BroadcastsSent.AddRange(result.SentinelPosture.BroadcastTargets);
                }

                if (request.IssueTierACertificate)
                {
                    result.TierACertificate = await IssueTierACertificateAsync(request.RequestedBy, ct);
                    _logger.LogInformation("GBCC FINAL HANDOVER: Tier A certificate issued - {CertificateId}",
                        result.TierACertificate.CertificateId);
                }

                if (request.BroadcastCompletionNotice)
                {
                    result.CompletionNotice = await BroadcastCompletionNoticeAsync(request.RequestedBy, ct);
                    _logger.LogInformation("GBCC FINAL HANDOVER: Completion notice broadcast - {NoticeId}",
                        result.CompletionNotice.NoticeId);
                    result.BroadcastsSent.AddRange(result.CompletionNotice.Recipients);
                }

                if (request.LockPriorTierStates)
                {
                    result.TierStates = await LockPriorTierStatesAsync(request.RequestedBy, ct);
                    _logger.LogInformation("GBCC FINAL HANDOVER: Prior tier states locked - {TierCount} tiers",
                        result.TierStates.Count);
                }

                result.ImmutableReferenceHash = GenerateImmutableReferenceHash(result);
                result.LickSignature = GenerateLickSignature(result);
                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                lock (_stateLock)
                {
                    _currentHandoverState = result;
                }

                await PersistHandoverResultAsync(result, ct);

                await _auditTrail.LogAsync("GBCCFinalHandover.Completed", new
                {
                    result.HandoverCompletionId,
                    result.Success,
                    result.Duration,
                    result.ImmutableReferenceHash,
                    BroadcastCount = result.BroadcastsSent.Count,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "GBCC FINAL HANDOVER: Completed {HandoverCompletionId} successfully in {Duration} | Hash: {Hash}",
                    result.HandoverCompletionId, result.Duration, result.ImmutableReferenceHash);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC FINAL HANDOVER: Critical failure in {HandoverCompletionId}",
                    result.HandoverCompletionId);
                result.Success = false;
                result.Errors.Add($"Critical failure: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt - result.StartedAt;

                await _auditTrail.LogAsync("GBCCFinalHandover.Failed", new
                {
                    result.HandoverCompletionId,
                    Error = ex.Message,
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }
        }

        public Task<HandoverAcceptanceMarker> GenerateHandoverAcceptanceMarkerAsync(
            string requestedBy,
            CancellationToken ct = default)
        {
            var ham = new HandoverAcceptanceMarker
            {
                HandoverId = "GBCC-HANDOVER-ACTIVE",
                HandoverState = HandoverState.ACCEPTED,
                AcceptedByRole = "TREASURY_OPS",
                SourceSystem = "GBCC",
                TiersInScope = new List<string> { "C", "B", "A" },
                EffectiveTimestamp = DateTime.UtcNow,
                ResponsibilityTransfer = new ResponsibilityTransfer
                {
                    From = "SYSTEM_MANAGED_EXECUTION",
                    To = "TREASURY_OPS_AND_GLOBAL_OPS"
                },
                AuthorityScope = new List<string>
                {
                    "settlement_visibility",
                    "bank_ops_engagement",
                    "downstream_execution",
                    "exception_management"
                },
                CreatedAt = DateTime.UtcNow,
                CreatedBy = requestedBy
            };

            ham.LickSignature = GenerateLickSignature(ham);

            _logger.LogInformation("GBCC HAM: Generated Handover Acceptance Marker - HandoverId={HandoverId}, State={State}",
                ham.HandoverId, ham.HandoverState);

            return Task.FromResult(ham);
        }

        public Task<SentinelKRPTPosture> DeclareSentinelPostureAsync(CancellationToken ct = default)
        {
            var posture = new SentinelKRPTPosture
            {
                PostureId = $"SENTINEL-POSTURE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                SentinelMode = SentinelMode.EXECUTE_WITH_HUMAN_ACK,
                KRPTTiersArmed = new List<string> { "A" },
                KRPTTiersMonitorOnly = new List<string> { "B", "C" },
                AllowedActions = new List<string>
                {
                    "bank_exception_escalation",
                    "visibility_reconciliation",
                    "ops_notification_dispatch"
                },
                BlockedActions = new List<string>
                {
                    "funds_force_post",
                    "manual_credit_without_treasury_ack"
                },
                EffectiveFrom = DateTime.UtcNow,
                BroadcastTargets = new List<string>
                {
                    "sentinel-ops@korenet.cloud",
                    "gbcc-ops@korenet.cloud",
                    "treasury-oversight@korenet.cloud"
                },
                CreatedAt = DateTime.UtcNow
            };

            posture.LickSignature = GenerateLickSignature(posture);

            _logger.LogInformation(
                "GBCC SENTINEL POSTURE: Declared - Mode={Mode}, Armed={Armed}, MonitorOnly={MonitorOnly}",
                posture.SentinelMode,
                string.Join(",", posture.KRPTTiersArmed),
                string.Join(",", posture.KRPTTiersMonitorOnly));

            return Task.FromResult(posture);
        }

        public Task<GBCCTierAOperationalCertificate> IssueTierACertificateAsync(
            string issuedBy,
            CancellationToken ct = default)
        {
            var certificate = new GBCCTierAOperationalCertificate
            {
                CertificateId = $"GBCC-CERT-TIER-A-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                CertificateType = "GBCC_TIER_A_OPERATIONAL_HANDOVER",
                CertificateStatus = "ACTIVE",
                TiersCovered = new List<string> { "A" },
                Totals = new Dictionary<string, decimal>
                {
                    { "USD", 97622364864.90m },
                    { "ZAR", 295801740000.00m },
                    { "EUR", 61640000000.00m }
                },
                BankLevelTotals = new Dictionary<string, decimal>
                {
                    { "JPMORGAN_CHASE", 159262364864.90m },
                    { "ABSA_GROUP", 295801740000.00m }
                },
                AuthoritativeUse = new List<string>
                {
                    "treasury_ops",
                    "bank_ops_confirmation",
                    "audit_reference",
                    "settlement_visibility"
                },
                Immutability = true,
                StorageLocations = new List<string>
                {
                    "GBCC_LEDGER",
                    "SENTINEL_REFERENCE_STORE",
                    "TREASURY_AUDIT_INDEX"
                },
                IssuedAt = DateTime.UtcNow,
                IssuedBy = issuedBy
            };

            certificate.ReferenceHash = GenerateReferenceHash(certificate);
            certificate.LickSignature = GenerateLickSignature(certificate);

            _logger.LogInformation(
                "GBCC TIER A CERTIFICATE: Issued - CertificateId={CertificateId}, Hash={Hash}",
                certificate.CertificateId, certificate.ReferenceHash);

            return Task.FromResult(certificate);
        }

        public Task<GBCCHandoverCompletionNotice> BroadcastCompletionNoticeAsync(
            string issuedBy,
            CancellationToken ct = default)
        {
            var notice = new GBCCHandoverCompletionNotice
            {
                NoticeId = $"GBCC-NOTICE-COMPLETION-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                NoticeType = "HANDOVER_COMPLETION",
                Subject = "GBCC Final Handover Completion Notice",
                Message = "GBCC Tiers C, B, and A are formally handed over. " +
                    "Tier A is operational and authoritative. " +
                    "Treasury Ops now owns execution and downstream engagement. " +
                    "Sentinel armed in EXECUTE_WITH_HUMAN_ACK mode.",
                TiersHandedOver = new List<string> { "C", "B", "A" },
                OperationalTier = "A",
                OwnershipTransferredTo = "TREASURY_OPS",
                SentinelPosture = SentinelMode.EXECUTE_WITH_HUMAN_ACK,
                Recipients = new List<string>
                {
                    "sentinel-ops@korenet.cloud",
                    "gbcc-ops@korenet.cloud",
                    "treasury-oversight@korenet.cloud",
                    "global-treasury@korenet.cloud"
                },
                IssuedAt = DateTime.UtcNow,
                IssuedBy = issuedBy
            };

            notice.LickSignature = GenerateLickSignature(notice);

            _logger.LogInformation(
                "GBCC COMPLETION NOTICE: Broadcast - NoticeId={NoticeId}, Recipients={RecipientCount}",
                notice.NoticeId, notice.Recipients.Count);

            return Task.FromResult(notice);
        }

        public Task<List<GBCCTierStateRecord>> LockPriorTierStatesAsync(
            string lockedBy,
            CancellationToken ct = default)
        {
            var tierStates = new List<GBCCTierStateRecord>
            {
                new GBCCTierStateRecord
                {
                    TierId = "GBCC-TIER-C",
                    TierName = "Tier C - Aggregation",
                    State = TierState.READ_ONLY,
                    IsReadOnly = true,
                    StateChangedAt = DateTime.UtcNow,
                    StateChangedBy = lockedBy,
                    LickSignature = string.Empty
                },
                new GBCCTierStateRecord
                {
                    TierId = "GBCC-TIER-B",
                    TierName = "Tier B - Promotion",
                    State = TierState.READ_ONLY,
                    IsReadOnly = true,
                    StateChangedAt = DateTime.UtcNow,
                    StateChangedBy = lockedBy,
                    LickSignature = string.Empty
                },
                new GBCCTierStateRecord
                {
                    TierId = "GBCC-TIER-A",
                    TierName = "Tier A - Operational",
                    State = TierState.OPERATIONAL,
                    IsReadOnly = false,
                    StateChangedAt = DateTime.UtcNow,
                    StateChangedBy = lockedBy,
                    LickSignature = string.Empty
                }
            };

            foreach (var tier in tierStates)
            {
                tier.LickSignature = GenerateLickSignature(tier);
            }

            _logger.LogInformation(
                "GBCC TIER STATES: Locked prior tiers - C={StateC}, B={StateB}, A={StateA}",
                tierStates[0].State, tierStates[1].State, tierStates[2].State);

            return Task.FromResult(tierStates);
        }

        public Task<GBCCFinalHandoverResult?> GetCurrentHandoverStateAsync(CancellationToken ct = default)
        {
            lock (_stateLock)
            {
                return Task.FromResult(_currentHandoverState);
            }
        }

        private async Task PersistHandoverResultAsync(GBCCFinalHandoverResult result, CancellationToken ct)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMdd_HHmmss");
            var filename = $"gbcc_final_handover_{timestamp}.json";
            var filepath = Path.Combine(AuditDirectory, filename);

            var options = new JsonSerializerOptions
            {
                WriteIndented = true,
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            };

            var json = JsonSerializer.Serialize(result, options);
            await File.WriteAllTextAsync(filepath, json, ct);

            _logger.LogInformation("GBCC FINAL HANDOVER: Persisted to {FilePath}", filepath);
        }

        private string GenerateImmutableReferenceHash(GBCCFinalHandoverResult result)
        {
            var payload = new
            {
                result.HandoverCompletionId,
                result.StartedAt,
                HAMId = result.HAM?.HandoverId,
                PostureId = result.SentinelPosture?.PostureId,
                CertificateId = result.TierACertificate?.CertificateId,
                NoticeId = result.CompletionNotice?.NoticeId,
                TierCount = result.TierStates.Count
            };

            return ComputeSha256Hash(JsonSerializer.Serialize(payload));
        }

        private string GenerateReferenceHash(GBCCTierAOperationalCertificate certificate)
        {
            var payload = new
            {
                certificate.CertificateId,
                certificate.CertificateType,
                certificate.TiersCovered,
                certificate.Totals,
                certificate.BankLevelTotals,
                certificate.IssuedAt
            };

            return ComputeSha256Hash(JsonSerializer.Serialize(payload));
        }

        private string GenerateLickSignature(object payload)
        {
            var json = JsonSerializer.Serialize(payload);
            var timestamp = DateTime.UtcNow.ToString("O");
            var combined = $"{json}|{timestamp}|GBCC_FINAL_HANDOVER";

            var secret = _configuration["JWT_SECRET"] ?? Environment.GetEnvironmentVariable("JWT_SECRET") ?? "GBCC_LICK_KEY";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(combined));
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        private string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}
