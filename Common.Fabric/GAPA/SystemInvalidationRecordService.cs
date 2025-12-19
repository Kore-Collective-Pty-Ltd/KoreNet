using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// System Invalidation Record (SIR) Service
    /// Emits immutable invalidation records when Post-Release Watchdog detects regression.
    /// Automatically triggered when holds are applied after SCC issuance.
    /// Version: 7.7.77.7.7
    /// </summary>
    public interface ISystemInvalidationRecordService
    {
        Task<SirEmitResult> EmitInvalidationAsync(SirEmitRequest request, CancellationToken ct = default);
        Task<SystemInvalidationRecordEntity?> GetInvalidationAsync(string invalidationId, CancellationToken ct = default);
        Task<IReadOnlyList<SystemInvalidationRecordEntity>> GetInvalidationsByCertificateAsync(string certificateId, CancellationToken ct = default);
        Task<SirVerificationResult> VerifyInvalidationAsync(string invalidationId, CancellationToken ct = default);
        Task<SirEmitResult> EmitFromAnomalyAsync(string certificateId, AnomalyReport anomalyReport, CancellationToken ct = default);
        Task<SirEmitResult> EmitFromHoldApplicationAsync(string certificateId, string holdType, string holdReason, CancellationToken ct = default);
    }

    public class SystemInvalidationRecordService : ISystemInvalidationRecordService
    {
        private readonly ILogger<SystemInvalidationRecordService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickKeyService _lickKeyService;
        private readonly ISystemClearanceCertificateService _sccService;

        private static readonly ConcurrentDictionary<string, SystemInvalidationRecordEntity> _invalidations = new();
        private static readonly ConcurrentDictionary<string, List<string>> _certificateInvalidations = new();

        private static readonly JsonSerializerOptions _jsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
        };

        private const string SYSTEM_SIGNER_ID = "KORENET-SYSTEM";
        private const string LICK_SIGNER_ID = "KORENET-LICK";
        private const string SENTINEL_SIGNER_ID = "KORENET-SENTINEL";

        public SystemInvalidationRecordService(
            ILogger<SystemInvalidationRecordService> logger,
            IAuditTrail auditTrail,
            ILickKeyService lickKeyService,
            ISystemClearanceCertificateService sccService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickKeyService = lickKeyService;
            _sccService = sccService;
        }

        public async Task<SirEmitResult> EmitInvalidationAsync(SirEmitRequest request, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SIR-EMIT");
            _logger.LogWarning("SIR Emission requested for CertificateId: {CertificateId}, ReasonCode: {ReasonCode}, TraceId: {TraceId}",
                SanitizeForLog(request.CertificateId), request.ReasonCode, traceId);

            var result = new SirEmitResult
            {
                CertificateId = request.CertificateId
            };

            try
            {
                var certificate = await _sccService.GetCertificateAsync(request.CertificateId, ct);
                if (certificate == null)
                {
                    result.Success = false;
                    result.ErrorCode = "CERTIFICATE_NOT_FOUND";
                    result.ErrorMessage = $"Certificate not found: {request.CertificateId}";
                    return result;
                }

                if (string.IsNullOrEmpty(request.OriginalConfirmationHash))
                {
                    request.OriginalConfirmationHash = certificate.FinalConfirmationHash;
                }

                if (string.IsNullOrEmpty(request.GlobalOperationId))
                {
                    request.GlobalOperationId = certificate.GlobalOperationId;
                }

                var invalidationId = GenerateInvalidationId();
                var detectedAt = DateTime.UtcNow;

                var invalidation = new SystemInvalidationRecordEntity
                {
                    Id = Guid.NewGuid(),
                    InvalidationId = invalidationId,
                    CertificateId = request.CertificateId,
                    CertificateEntityId = certificate.Id,
                    GlobalOperationId = request.GlobalOperationId,
                    OriginalConfirmationHash = request.OriginalConfirmationHash,
                    ReasonCode = request.ReasonCode.ToString(),
                    ReasonDescription = request.ReasonDescription,
                    RegressionDetails = request.RegressionDetails,
                    PreviousValue = request.PreviousValue,
                    CurrentValue = request.CurrentValue,
                    AffectedField = request.AffectedField,
                    LedgerId = request.LedgerId ?? certificate.LedgerId,
                    AccountId = request.AccountId ?? certificate.AccountId,
                    VaultId = request.VaultId ?? certificate.VaultId,
                    KoreId = request.KoreId ?? certificate.KoreId,
                    Uetr = request.Uetr ?? certificate.Uetr,
                    WatchdogId = request.WatchdogId,
                    MonitorTraceId = request.MonitorTraceId,
                    AnomalyReportJson = request.AnomalyReportJson,
                    DeltaReportJson = request.DeltaReportJson,
                    RegressionFrozen = true,
                    SentinelAlerted = true,
                    RequiresHumanOverride = true,
                    Severity = request.Severity.ToString(),
                    DetectedAt = detectedAt,
                    CreatedAt = DateTime.UtcNow
                };

                var invalidationHash = ComputeInvalidationHash(invalidation);
                invalidation.InvalidationHash = invalidationHash;

                invalidation.SystemSignature = await SignAsync(invalidationHash, SYSTEM_SIGNER_ID, ct);
                invalidation.LickSignature = await SignAsync(invalidationHash, LICK_SIGNER_ID, ct);
                invalidation.SentinelSignature = await SignAsync(invalidationHash, SENTINEL_SIGNER_ID, ct);

                _invalidations[invalidationId] = invalidation;

                _certificateInvalidations.AddOrUpdate(
                    request.CertificateId,
                    new List<string> { invalidationId },
                    (key, existing) => { existing.Add(invalidationId); return existing; });

                await _sccService.MarkInvalidatedAsync(request.CertificateId, invalidation.Id, ct);

                result.Success = true;
                result.InvalidationId = invalidationId;
                result.InvalidationHash = invalidationHash;
                result.InvalidationRecord = invalidation;
                result.EmittedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("SirEmitted", new
                {
                    invalidationId,
                    request.CertificateId,
                    request.GlobalOperationId,
                    reasonCode = request.ReasonCode.ToString(),
                    invalidationHash,
                    severity = request.Severity.ToString(),
                    traceId
                });

                _logger.LogWarning("SIR emitted: {InvalidationId} for certificate {CertificateId}, Reason: {ReasonCode}",
                    SanitizeForLog(invalidationId), SanitizeForLog(request.CertificateId), request.ReasonCode);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SIR emission failed for certificate {CertificateId}", SanitizeForLog(request.CertificateId));
                result.Success = false;
                result.ErrorCode = "EMISSION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SystemInvalidationRecordEntity?> GetInvalidationAsync(string invalidationId, CancellationToken ct = default)
        {
            _invalidations.TryGetValue(invalidationId, out var invalidation);
            return invalidation;
        }

        public async Task<IReadOnlyList<SystemInvalidationRecordEntity>> GetInvalidationsByCertificateAsync(string certificateId, CancellationToken ct = default)
        {
            var result = new List<SystemInvalidationRecordEntity>();

            if (_certificateInvalidations.TryGetValue(certificateId, out var invalidationIds))
            {
                foreach (var id in invalidationIds)
                {
                    if (_invalidations.TryGetValue(id, out var invalidation))
                    {
                        result.Add(invalidation);
                    }
                }
            }

            return result;
        }

        public async Task<SirVerificationResult> VerifyInvalidationAsync(string invalidationId, CancellationToken ct = default)
        {
            var result = new SirVerificationResult
            {
                InvalidationId = invalidationId,
                VerifiedAt = DateTime.UtcNow
            };

            try
            {
                var invalidation = await GetInvalidationAsync(invalidationId, ct);
                if (invalidation == null)
                {
                    result.Valid = false;
                    result.ErrorMessage = "Invalidation record not found";
                    return result;
                }

                var expectedHash = ComputeInvalidationHash(invalidation);
                result.HashValid = expectedHash == invalidation.InvalidationHash;

                result.SystemSignatureValid = await VerifySignatureAsync(
                    invalidation.InvalidationHash, invalidation.SystemSignature, SYSTEM_SIGNER_ID, ct);
                result.LickSignatureValid = await VerifySignatureAsync(
                    invalidation.InvalidationHash, invalidation.LickSignature, LICK_SIGNER_ID, ct);
                result.SentinelSignatureValid = await VerifySignatureAsync(
                    invalidation.InvalidationHash, invalidation.SentinelSignature, SENTINEL_SIGNER_ID, ct);

                result.Valid = result.HashValid &&
                               result.SystemSignatureValid &&
                               result.LickSignatureValid &&
                               result.SentinelSignatureValid;

                await _auditTrail.LogAsync("SirVerified", new
                {
                    invalidationId,
                    result.Valid,
                    result.HashValid,
                    result.SystemSignatureValid,
                    result.LickSignatureValid,
                    result.SentinelSignatureValid
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SIR verification failed for {InvalidationId}", SanitizeForLog(invalidationId));
                result.Valid = false;
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SirEmitResult> EmitFromAnomalyAsync(string certificateId, AnomalyReport anomalyReport, CancellationToken ct = default)
        {
            if (!anomalyReport.HasAnomalies || anomalyReport.Anomalies.Count == 0)
            {
                return new SirEmitResult
                {
                    Success = false,
                    CertificateId = certificateId,
                    ErrorCode = "NO_ANOMALIES",
                    ErrorMessage = "No anomalies detected in report"
                };
            }

            var primaryAnomaly = anomalyReport.Anomalies[0];
            var reasonCode = MapAnomalyTypeToReasonCode(primaryAnomaly.AnomalyType);

            var request = new SirEmitRequest
            {
                CertificateId = certificateId,
                ReasonCode = reasonCode,
                ReasonDescription = $"Anomaly detected: {primaryAnomaly.AnomalyType}",
                RegressionDetails = primaryAnomaly.Description,
                PreviousValue = primaryAnomaly.ExpectedValue,
                CurrentValue = primaryAnomaly.ActualValue,
                AffectedField = primaryAnomaly.AnomalyType.ToString(),
                MonitorTraceId = anomalyReport.TraceId,
                AnomalyReportJson = JsonSerializer.Serialize(anomalyReport, _jsonOptions),
                Severity = MapAnomalySeverityToSirSeverity(primaryAnomaly.Severity)
            };

            return await EmitInvalidationAsync(request, ct);
        }

        public async Task<SirEmitResult> EmitFromHoldApplicationAsync(string certificateId, string holdType, string holdReason, CancellationToken ct = default)
        {
            _logger.LogWarning("Hold application detected after SCC issuance: Certificate={CertificateId}, HoldType={HoldType}",
                SanitizeForLog(certificateId), holdType);

            var reasonCode = MapHoldTypeToReasonCode(holdType);

            var request = new SirEmitRequest
            {
                CertificateId = certificateId,
                ReasonCode = reasonCode,
                ReasonDescription = $"Hold applied after SCC issuance: {holdType}",
                RegressionDetails = holdReason,
                AffectedField = holdType,
                CurrentValue = "HOLD_APPLIED",
                PreviousValue = "NONE",
                WatchdogId = "POST_SCC_HOLD_GUARD",
                Severity = SirSeverity.CRITICAL
            };

            return await EmitInvalidationAsync(request, ct);
        }

        private string GenerateInvalidationId()
        {
            return $"SIR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        }

        private string ComputeInvalidationHash(SystemInvalidationRecordEntity invalidation)
        {
            var data = new
            {
                invalidation.InvalidationId,
                invalidation.CertificateId,
                invalidation.GlobalOperationId,
                invalidation.OriginalConfirmationHash,
                invalidation.ReasonCode,
                invalidation.ReasonDescription,
                invalidation.DetectedAt
            };

            var json = JsonSerializer.Serialize(data, _jsonOptions);
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(json));
            return Convert.ToHexString(hash).ToLower();
        }

        private async Task<string> SignAsync(string data, string signerId, CancellationToken ct)
        {
            try
            {
                return await _lickKeyService.SignAsync(data, signerId, ct);
            }
            catch
            {
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes($"KORENET-{signerId}-KEY"));
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
                return Convert.ToBase64String(hash);
            }
        }

        private async Task<bool> VerifySignatureAsync(string data, string signature, string signerId, CancellationToken ct)
        {
            try
            {
                var expectedSignature = await SignAsync(data, signerId, ct);
                return string.Equals(expectedSignature, signature, StringComparison.Ordinal);
            }
            catch
            {
                return false;
            }
        }

        private SirReasonCode MapAnomalyTypeToReasonCode(AnomalyType anomalyType)
        {
            return anomalyType switch
            {
                AnomalyType.LEDGER_BUCKET_CHANGED => SirReasonCode.LEDGER_BUCKET_CHANGED,
                AnomalyType.COMPLIANCE_FLAG_REINTRODUCED => SirReasonCode.COMPLIANCE_FLAG_REINTRODUCED,
                AnomalyType.UTILISATION_CAP_APPLIED => SirReasonCode.UTILISATION_CAP_APPLIED,
                AnomalyType.POSTING_REVERSED => SirReasonCode.POSTING_REVERSED,
                AnomalyType.CORRESPONDENT_REJECTED => SirReasonCode.CORRESPONDENT_REJECTED,
                _ => SirReasonCode.LEDGER_BUCKET_CHANGED
            };
        }

        private SirReasonCode MapHoldTypeToReasonCode(string holdType)
        {
            return holdType.ToUpperInvariant() switch
            {
                "COMPLIANCE_HOLD" or "COMPLIANCE" or "AML_HOLD" or "FRAUD_HOLD" => SirReasonCode.COMPLIANCE_FLAG_REINTRODUCED,
                "UTILISATION_CAP" or "CAP" or "LIMIT" => SirReasonCode.UTILISATION_CAP_APPLIED,
                "POSTING_HOLD" or "POSTING_REVERSAL" => SirReasonCode.POSTING_REVERSED,
                "CORRESPONDENT_HOLD" or "CORRESPONDENT_REJECTION" => SirReasonCode.CORRESPONDENT_REJECTED,
                _ => SirReasonCode.LEDGER_BUCKET_CHANGED
            };
        }

        private SirSeverity MapAnomalySeverityToSirSeverity(AnomalySeverity severity)
        {
            return severity switch
            {
                AnomalySeverity.LOW => SirSeverity.LOW,
                AnomalySeverity.MEDIUM => SirSeverity.MEDIUM,
                AnomalySeverity.HIGH => SirSeverity.HIGH,
                AnomalySeverity.CRITICAL => SirSeverity.CRITICAL,
                _ => SirSeverity.HIGH
            };
        }

        private string GenerateTraceId(string prefix)
        {
            return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        }

        private static string SanitizeForLog(string? input, int maxLength = 128)
        {
            if (string.IsNullOrEmpty(input))
                return "[empty]";
            var sanitized = new StringBuilder(Math.Min(input.Length, maxLength));
            foreach (var c in input)
            {
                if (char.IsControl(c)) continue;
                if (sanitized.Length >= maxLength) break;
                sanitized.Append(c);
            }
            return input.Length > maxLength ? sanitized.ToString() + "..." : sanitized.ToString();
        }
    }
}
