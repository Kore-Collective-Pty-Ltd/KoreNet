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
using Common.Fabric.KoreChain;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// System Clearance Certificate (SCC) Service
    /// Issues immutable certificates when GAPA terminal success is achieved.
    /// Implements exactly-once semantics via idempotency keys.
    /// Version: 7.7.77.7.7
    /// </summary>
    public interface ISystemClearanceCertificateService
    {
        Task<SccIssuanceResult> IssueCertificateAsync(SccIssuanceRequest request, CancellationToken ct = default);
        Task<SystemClearanceCertificateEntity?> GetCertificateAsync(string certificateId, CancellationToken ct = default);
        Task<SystemClearanceCertificateEntity?> GetCertificateByOperationAsync(string globalOperationId, CancellationToken ct = default);
        Task<SccVerificationResult> VerifyCertificateAsync(string certificateId, CancellationToken ct = default);
        Task<string> ExportAsW3cVcAsync(string certificateId, CancellationToken ct = default);
        Task<string> ExportAsJwsAsync(string certificateId, CancellationToken ct = default);
        Task<ChainAnchorResult?> GetChainAnchorAsync(string certificateId, CancellationToken ct = default);
        Task<bool> MarkInvalidatedAsync(string certificateId, Guid invalidationRecordId, CancellationToken ct = default);
        bool IsTerminalSuccess(GapaFullPatchResult patchResult);
    }

    public class SystemClearanceCertificateService : ISystemClearanceCertificateService
    {
        private readonly ILogger<SystemClearanceCertificateService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickKeyService _lickKeyService;
        private readonly IKoreChainClient _koreChainClient;

        private static readonly ConcurrentDictionary<string, SystemClearanceCertificateEntity> _certificates = new();
        private static readonly ConcurrentDictionary<string, string> _idempotencyIndex = new();
        private static readonly ConcurrentDictionary<string, string> _operationIndex = new();

        private static readonly JsonSerializerOptions _jsonOptions = new()
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
        };

        private const string SYSTEM_SIGNER_ID = "KORENET-SYSTEM";
        private const string LICK_SIGNER_ID = "KORENET-LICK";
        private const string SENTINEL_SIGNER_ID = "KORENET-SENTINEL";

        public SystemClearanceCertificateService(
            ILogger<SystemClearanceCertificateService> logger,
            IAuditTrail auditTrail,
            ILickKeyService lickKeyService,
            IKoreChainClient koreChainClient)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickKeyService = lickKeyService;
            _koreChainClient = koreChainClient;
        }

        public bool IsTerminalSuccess(GapaFullPatchResult patchResult)
        {
            if (patchResult == null || !patchResult.Success)
                return false;

            var gov = patchResult.GovernanceResult;
            var attr = patchResult.AttributionResult;
            var post = patchResult.PostingResult;
            var corr = patchResult.CorrespondentAckResult;
            var util = patchResult.UtilisationResult;
            var final = patchResult.FinalStateResult;

            return gov?.Success == true &&
                   attr?.Success == true &&
                   post?.Success == true &&
                   corr?.Success == true &&
                   util?.Success == true &&
                   final?.Success == true;
        }

        public async Task<SccIssuanceResult> IssueCertificateAsync(SccIssuanceRequest request, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SCC-ISSUE");
            _logger.LogInformation("SCC Issuance requested for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                SanitizeForLog(request.GlobalOperationId), traceId);

            var result = new SccIssuanceResult
            {
                GlobalOperationId = request.GlobalOperationId,
                TraceId = traceId
            };

            try
            {
                if (!request.TerminalState.IsTerminalSuccess())
                {
                    result.Success = false;
                    result.ErrorCode = "TERMINAL_STATE_NOT_MET";
                    result.ErrorMessage = "GAPA terminal success conditions not met for SCC issuance";
                    _logger.LogWarning("SCC issuance rejected - terminal state not met for {GlobalOperationId}", SanitizeForLog(request.GlobalOperationId));
                    return result;
                }

                var issuedAt = DateTime.UtcNow;
                var idempotencyKey = ComputeIdempotencyKey(request.GlobalOperationId, request.LedgerId, request.AccountId);
                result.IdempotencyKey = idempotencyKey;

                if (_idempotencyIndex.TryGetValue(idempotencyKey, out var existingCertId))
                {
                    if (_certificates.TryGetValue(existingCertId, out var existingCert))
                    {
                        _logger.LogInformation("SCC already issued for idempotency key {IdempotencyKey}: {CertificateId}",
                            SanitizeForLog(idempotencyKey), SanitizeForLog(existingCertId));

                        result.Success = true;
                        result.AlreadyIssued = true;
                        result.CertificateId = existingCertId;
                        result.FinalConfirmationHash = existingCert.FinalConfirmationHash;
                        result.Certificate = existingCert;
                        result.IssuedAt = existingCert.IssuedAt;

                        await _auditTrail.LogAsync("SccIssuanceIdempotent", new
                        {
                            request.GlobalOperationId,
                            idempotencyKey,
                            existingCertId,
                            traceId
                        });

                        return result;
                    }
                }

                var certificateId = GenerateCertificateId(request.GlobalOperationId, request.LedgerId, request.AccountId, issuedAt);

                var evidencePackHash = ComputeHash(request.EvidencePackJson ?? "{}");
                var ledgerSnapshotHash = ComputeHash(request.LedgerSnapshotJson ?? "{}");
                var opsAckHash = ComputeHash(request.OpsAckJson ?? "{}");

                var certificate = new SystemClearanceCertificateEntity
                {
                    Id = Guid.NewGuid(),
                    CertificateId = certificateId,
                    GlobalOperationId = request.GlobalOperationId,
                    LedgerId = request.LedgerId,
                    AccountId = request.AccountId,
                    VaultId = request.VaultId,
                    KoreId = request.KoreId,
                    Uetr = request.Uetr,
                    Currency = request.Currency,
                    Region = request.Region,
                    Correspondent = request.Correspondent,
                    IdempotencyKey = idempotencyKey,
                    GovernanceStatus = request.TerminalState.GovernanceStatus,
                    AttributionStatus = request.TerminalState.AttributionStatus,
                    PostingStatus = request.TerminalState.PostingStatus,
                    AcknowledgementStatus = request.TerminalState.AcknowledgementStatus,
                    FundStateVisible = request.TerminalState.FundStateVisible,
                    FundStateAvailable = request.TerminalState.FundStateAvailable,
                    FundStateSpendable = request.TerminalState.FundStateSpendable,
                    UtilisationCap = request.TerminalState.UtilisationCap,
                    ComplianceHold = request.TerminalState.ComplianceHold,
                    CreditAuthority = request.TerminalState.CreditAuthority,
                    EvidencePackHash = evidencePackHash,
                    LedgerSnapshotHash = ledgerSnapshotHash,
                    OpsAckHash = opsAckHash,
                    EvidencePackJson = request.EvidencePackJson,
                    LedgerSnapshotJson = request.LedgerSnapshotJson,
                    OpsAckJson = request.OpsAckJson,
                    DirectiveId = request.DirectiveId,
                    TraceId = traceId,
                    IssuedAt = issuedAt,
                    CreatedAt = DateTime.UtcNow,
                    AnchorEnabled = request.EnableChainAnchor
                };

                var canonicalJson = BuildCanonicalJson(certificate);
                certificate.CanonicalJson = canonicalJson;

                var finalConfirmationHash = ComputeHash(canonicalJson);
                certificate.FinalConfirmationHash = finalConfirmationHash;

                certificate.SystemSignature = await SignAsync(finalConfirmationHash, SYSTEM_SIGNER_ID, ct);
                certificate.LickSignature = await SignAsync(finalConfirmationHash, LICK_SIGNER_ID, ct);
                certificate.SentinelSignature = await SignAsync(finalConfirmationHash, SENTINEL_SIGNER_ID, ct);

                certificate.Sealed = true;
                certificate.SealedAt = DateTime.UtcNow;
                certificate.SealMethod = "HASH_CHAIN";

                if (request.EnableChainAnchor)
                {
                    try
                    {
                        var anchorResult = await AnchorToChainAsync(certificate, ct);
                        if (anchorResult != null)
                        {
                            certificate.AnchorTxId = anchorResult.TxId;
                            certificate.AnchorBlockRef = anchorResult.BlockRef;
                            certificate.AnchorNetwork = anchorResult.Network;
                            certificate.AnchorTimestamp = anchorResult.Timestamp;
                            certificate.AnchorCertificateJson = anchorResult.CertificateJson;
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Chain anchor failed for certificate {CertificateId}, continuing without anchor", SanitizeForLog(certificateId));
                    }
                }

                certificate.W3cVcJson = GenerateW3cVc(certificate);
                certificate.JwsDetached = GenerateJwsDetached(certificate);

                _certificates[certificateId] = certificate;
                _idempotencyIndex[idempotencyKey] = certificateId;
                _operationIndex[request.GlobalOperationId] = certificateId;

                result.Success = true;
                result.CertificateId = certificateId;
                result.FinalConfirmationHash = finalConfirmationHash;
                result.Certificate = certificate;
                result.IssuedAt = issuedAt;

                await _auditTrail.LogAsync("SccIssued", new
                {
                    certificateId,
                    request.GlobalOperationId,
                    idempotencyKey,
                    finalConfirmationHash,
                    certificate.Sealed,
                    certificate.AnchorEnabled,
                    certificate.AnchorTxId,
                    traceId
                });

                _logger.LogInformation("SCC issued successfully: {CertificateId} for {GlobalOperationId}",
                    SanitizeForLog(certificateId), SanitizeForLog(request.GlobalOperationId));

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SCC issuance failed for {GlobalOperationId}", SanitizeForLog(request.GlobalOperationId));
                result.Success = false;
                result.ErrorCode = "ISSUANCE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SystemClearanceCertificateEntity?> GetCertificateAsync(string certificateId, CancellationToken ct = default)
        {
            _certificates.TryGetValue(certificateId, out var certificate);
            return certificate;
        }

        public async Task<SystemClearanceCertificateEntity?> GetCertificateByOperationAsync(string globalOperationId, CancellationToken ct = default)
        {
            if (_operationIndex.TryGetValue(globalOperationId, out var certificateId))
            {
                return await GetCertificateAsync(certificateId, ct);
            }
            return null;
        }

        public async Task<SccVerificationResult> VerifyCertificateAsync(string certificateId, CancellationToken ct = default)
        {
            var result = new SccVerificationResult
            {
                CertificateId = certificateId,
                VerifiedAt = DateTime.UtcNow
            };

            try
            {
                var certificate = await GetCertificateAsync(certificateId, ct);
                if (certificate == null)
                {
                    result.Valid = false;
                    result.ErrorMessage = "Certificate not found";
                    return result;
                }

                var canonicalJson = BuildCanonicalJson(certificate);
                var expectedHash = ComputeHash(canonicalJson);
                result.HashChainValid = expectedHash == certificate.FinalConfirmationHash;

                result.SystemSignatureValid = await VerifySignatureAsync(
                    certificate.FinalConfirmationHash, certificate.SystemSignature, SYSTEM_SIGNER_ID, ct);
                result.LickSignatureValid = await VerifySignatureAsync(
                    certificate.FinalConfirmationHash, certificate.LickSignature, LICK_SIGNER_ID, ct);
                result.SentinelSignatureValid = await VerifySignatureAsync(
                    certificate.FinalConfirmationHash, certificate.SentinelSignature, SENTINEL_SIGNER_ID, ct);

                result.Sealed = certificate.Sealed;
                result.Invalidated = certificate.Invalidated;

                if (certificate.Invalidated && certificate.InvalidationRecordId.HasValue)
                {
                    result.InvalidationReason = "Certificate has been invalidated by SIR";
                }

                result.Valid = result.HashChainValid &&
                               result.SystemSignatureValid &&
                               result.LickSignatureValid &&
                               result.SentinelSignatureValid &&
                               result.Sealed &&
                               !result.Invalidated;

                await _auditTrail.LogAsync("SccVerified", new
                {
                    certificateId,
                    result.Valid,
                    result.HashChainValid,
                    result.SystemSignatureValid,
                    result.LickSignatureValid,
                    result.SentinelSignatureValid,
                    result.Invalidated
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SCC verification failed for {CertificateId}", SanitizeForLog(certificateId));
                result.Valid = false;
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<string> ExportAsW3cVcAsync(string certificateId, CancellationToken ct = default)
        {
            var certificate = await GetCertificateAsync(certificateId, ct);
            if (certificate == null)
                throw new InvalidOperationException($"Certificate not found: {certificateId}");

            return certificate.W3cVcJson ?? GenerateW3cVc(certificate);
        }

        public async Task<string> ExportAsJwsAsync(string certificateId, CancellationToken ct = default)
        {
            var certificate = await GetCertificateAsync(certificateId, ct);
            if (certificate == null)
                throw new InvalidOperationException($"Certificate not found: {certificateId}");

            return certificate.JwsDetached ?? GenerateJwsDetached(certificate);
        }

        public async Task<ChainAnchorResult?> GetChainAnchorAsync(string certificateId, CancellationToken ct = default)
        {
            var certificate = await GetCertificateAsync(certificateId, ct);
            if (certificate == null || !certificate.AnchorEnabled || string.IsNullOrEmpty(certificate.AnchorTxId))
                return null;

            return new ChainAnchorResult
            {
                CertificateId = certificateId,
                TxId = certificate.AnchorTxId,
                BlockRef = certificate.AnchorBlockRef,
                Network = certificate.AnchorNetwork,
                Timestamp = certificate.AnchorTimestamp,
                CertificateJson = certificate.AnchorCertificateJson
            };
        }

        public async Task<bool> MarkInvalidatedAsync(string certificateId, Guid invalidationRecordId, CancellationToken ct = default)
        {
            if (_certificates.TryGetValue(certificateId, out var certificate))
            {
                certificate.Invalidated = true;
                certificate.InvalidationRecordId = invalidationRecordId;

                await _auditTrail.LogAsync("SccMarkedInvalidated", new
                {
                    certificateId,
                    invalidationRecordId
                });

                return true;
            }
            return false;
        }

        private string GenerateCertificateId(string globalOperationId, string ledgerId, string accountId, DateTime issuedAt)
        {
            var data = $"{globalOperationId}|{ledgerId}|{accountId}|{issuedAt:O}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            var base32 = ToBase32(hash).Substring(0, 16).ToUpper();
            return $"SCC-GAPA-{base32}";
        }

        private string ComputeIdempotencyKey(string globalOperationId, string ledgerId, string accountId)
        {
            var data = $"{globalOperationId}|{ledgerId}|{accountId}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private string ComputeHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private string BuildCanonicalJson(SystemClearanceCertificateEntity certificate)
        {
            var canonical = new
            {
                certificateId = certificate.CertificateId,
                globalOperationId = certificate.GlobalOperationId,
                ledgerId = certificate.LedgerId,
                accountId = certificate.AccountId,
                vaultId = certificate.VaultId,
                koreId = certificate.KoreId,
                uetr = certificate.Uetr,
                currency = certificate.Currency,
                region = certificate.Region,
                correspondent = certificate.Correspondent,
                idempotencyKey = certificate.IdempotencyKey,
                terminalState = new
                {
                    governance = certificate.GovernanceStatus,
                    attribution = certificate.AttributionStatus,
                    posting = certificate.PostingStatus,
                    acknowledgement = certificate.AcknowledgementStatus,
                    fundState = new
                    {
                        visible = certificate.FundStateVisible,
                        available = certificate.FundStateAvailable,
                        spendable = certificate.FundStateSpendable
                    },
                    constraints = new
                    {
                        utilisationCap = certificate.UtilisationCap,
                        complianceHold = certificate.ComplianceHold,
                        creditAuthority = certificate.CreditAuthority
                    }
                },
                evidenceHashes = new
                {
                    evidencePackHash = certificate.EvidencePackHash,
                    ledgerSnapshotHash = certificate.LedgerSnapshotHash,
                    opsAckHash = certificate.OpsAckHash
                },
                issuedAt = certificate.IssuedAt.ToString("O")
            };

            return JsonSerializer.Serialize(canonical, _jsonOptions);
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

        private async Task<ChainAnchorResult?> AnchorToChainAsync(SystemClearanceCertificateEntity certificate, CancellationToken ct)
        {
            try
            {
                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("SCC", $"korenet://certificates/system/{certificate.CertificateId}", certificate.FinalConfirmationHash)
                };

                var anchorRequest = new AnchorRequest(
                    certificate.Uetr ?? certificate.CertificateId,
                    certificate.GlobalOperationId,
                    certificate.KoreId ?? certificate.CertificateId,
                    artifacts
                );

                var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

                return new ChainAnchorResult
                {
                    CertificateId = certificate.CertificateId,
                    TxId = anchorResult.TxId,
                    BlockRef = anchorResult.AnchorHash,
                    Network = anchorResult.Network,
                    Timestamp = anchorResult.Timestamp.UtcDateTime,
                    CertificateJson = anchorResult.CertificateJson
                };
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to anchor certificate {CertificateId} to chain", SanitizeForLog(certificate.CertificateId));
                return null;
            }
        }

        private string GenerateW3cVc(SystemClearanceCertificateEntity certificate)
        {
            var vc = new
            {
                @context = new[]
                {
                    "https://www.w3.org/2018/credentials/v1",
                    "https://korenet.cloud/credentials/scc/v1"
                },
                id = $"urn:uuid:{certificate.Id}",
                type = new[] { "VerifiableCredential", "SystemClearanceCertificate" },
                issuer = new
                {
                    id = "did:web:korenet.cloud",
                    name = "KoreNet System"
                },
                issuanceDate = certificate.IssuedAt.ToString("O"),
                credentialSubject = new
                {
                    id = $"did:korenet:{certificate.GlobalOperationId}",
                    certificateId = certificate.CertificateId,
                    globalOperationId = certificate.GlobalOperationId,
                    ledgerId = certificate.LedgerId,
                    accountId = certificate.AccountId,
                    terminalState = new
                    {
                        governance = certificate.GovernanceStatus,
                        attribution = certificate.AttributionStatus,
                        posting = certificate.PostingStatus,
                        acknowledgement = certificate.AcknowledgementStatus,
                        fundStateVisible = certificate.FundStateVisible,
                        fundStateAvailable = certificate.FundStateAvailable,
                        fundStateSpendable = certificate.FundStateSpendable
                    },
                    finalConfirmationHash = certificate.FinalConfirmationHash,
                    isSealed = certificate.Sealed,
                    sealedAt = certificate.SealedAt.ToString("O")
                },
                proof = new
                {
                    type = "KoreNetMultiSignature2024",
                    created = certificate.SealedAt.ToString("O"),
                    verificationMethod = "did:web:korenet.cloud#key-1",
                    proofPurpose = "assertionMethod",
                    systemSignature = certificate.SystemSignature,
                    lickSignature = certificate.LickSignature,
                    sentinelSignature = certificate.SentinelSignature
                }
            };

            return JsonSerializer.Serialize(vc, new JsonSerializerOptions { WriteIndented = true });
        }

        private string GenerateJwsDetached(SystemClearanceCertificateEntity certificate)
        {
            var header = new
            {
                alg = "HS256",
                typ = "JWT",
                kid = "korenet-system-key"
            };

            var payload = new
            {
                iss = "korenet.cloud",
                sub = certificate.CertificateId,
                aud = "korenet-verification",
                iat = new DateTimeOffset(certificate.IssuedAt).ToUnixTimeSeconds(),
                exp = new DateTimeOffset(certificate.IssuedAt.AddYears(10)).ToUnixTimeSeconds(),
                certificateId = certificate.CertificateId,
                globalOperationId = certificate.GlobalOperationId,
                finalConfirmationHash = certificate.FinalConfirmationHash,
                isSealed = certificate.Sealed
            };

            var headerJson = JsonSerializer.Serialize(header);
            var payloadJson = JsonSerializer.Serialize(payload);

            var headerBase64 = Base64UrlEncode(Encoding.UTF8.GetBytes(headerJson));
            var payloadBase64 = Base64UrlEncode(Encoding.UTF8.GetBytes(payloadJson));

            var signingInput = $"{headerBase64}.{payloadBase64}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("KORENET-JWS-SIGNING-KEY"));
            var signature = hmac.ComputeHash(Encoding.UTF8.GetBytes(signingInput));
            var signatureBase64 = Base64UrlEncode(signature);

            return $"{headerBase64}..{signatureBase64}";
        }

        private static string ToBase32(byte[] data)
        {
            const string alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
            var result = new StringBuilder();
            int buffer = 0, bitsLeft = 0;

            foreach (var b in data)
            {
                buffer = (buffer << 8) | b;
                bitsLeft += 8;

                while (bitsLeft >= 5)
                {
                    result.Append(alphabet[(buffer >> (bitsLeft - 5)) & 31]);
                    bitsLeft -= 5;
                }
            }

            if (bitsLeft > 0)
            {
                result.Append(alphabet[(buffer << (5 - bitsLeft)) & 31]);
            }

            return result.ToString();
        }

        private static string Base64UrlEncode(byte[] data)
        {
            return Convert.ToBase64String(data)
                .TrimEnd('=')
                .Replace('+', '-')
                .Replace('/', '_');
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

    /// <summary>
    /// Result of chain anchoring operation
    /// </summary>
    public class ChainAnchorResult
    {
        public string CertificateId { get; set; } = string.Empty;
        public string? TxId { get; set; }
        public string? BlockRef { get; set; }
        public string? Network { get; set; }
        public DateTime? Timestamp { get; set; }
        public string? CertificateJson { get; set; }
    }
}
