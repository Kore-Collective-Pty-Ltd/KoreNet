using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using IFICH.Module.Enums;
using IFICH.Module.Interfaces;
using IFICH.Module.Models;

namespace IFICH.Module.Services
{
    /// <summary>
    /// IFICH Legal Replay Service - Version 77777.7.7
    /// 
    /// LEGAL REPLAY ENGINE FOR COURT-ADMISSIBLE EVIDENCE.
    /// 
    /// This service implements:
    /// - Legal replay requests for reconstructing event history
    /// - Court-admissible evidence exports
    /// - Certified evidence bundles
    /// - Jurisdiction-specific formatting
    /// 
    /// Designed to be subpoenaed by courts and audited by sovereign authorities.
    /// </summary>
    public class LegalReplayService : ILegalReplayService
    {
        private readonly ILogger<LegalReplayService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;

        private static readonly ConcurrentDictionary<string, LegalReplayRequest> _requestsById = new();
        private static readonly ConcurrentDictionary<string, CourtAdmissibleExport> _exportsById = new();
        private static long _requestSequence = 0;
        private static long _exportSequence = 0;

        public LegalReplayService(
            ILogger<LegalReplayService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }

        public async Task<LegalReplayRequest> SubmitRequestAsync(
            SubmitLegalReplayRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_LEGAL: Submitting legal replay request. Requestor: {RequestorId}, Purpose: {Purpose}",
                request.RequestorId, request.Purpose);

            var sequence = Interlocked.Increment(ref _requestSequence);
            var now = DateTime.UtcNow;

            var requestHash = GenerateRequestHash(request, now, sequence);
            var lickSignature = GenerateLickSignature($"REQ-{sequence}", requestHash, now);

            using var rng = RandomNumberGenerator.Create();
            var idBytes = new byte[16];
            rng.GetBytes(idBytes);

            var legalRequest = new LegalReplayRequest
            {
                Id = new Guid(idBytes),
                RequestId = $"IFICH-LRQ-{sequence:D12}",
                RequestorId = request.RequestorId,
                RequestorType = request.RequestorType,
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                FromDate = request.FromDate,
                ToDate = request.ToDate,
                EvidenceTypes = request.EvidenceTypes,
                Purpose = request.Purpose,
                LegalBasis = request.LegalBasis,
                CourtReference = request.CourtReference,
                Status = "SUBMITTED",
                SubmittedAt = now,
                RequestHash = requestHash,
                LickSignature = lickSignature,
                Metadata = request.Metadata
            };

            _requestsById[legalRequest.RequestId] = legalRequest;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = request.KoreId ?? legalRequest.RequestId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "LEGAL_REPLAY_REQUEST_SUBMITTED",
                    legalRequest.Id,
                    legalRequest.RequestId,
                    legalRequest.RequestorId,
                    legalRequest.RequestorType,
                    legalRequest.KoreId,
                    legalRequest.Purpose,
                    legalRequest.LegalBasis,
                    legalRequest.CourtReference,
                    legalRequest.RequestHash,
                    legalRequest.LickSignature,
                    legalRequest.SubmittedAt
                }),
                RecordedBy = "IFICH_LEGAL_REPLAY"
            }, ct);

            _logger.LogInformation(
                "IFICH_LEGAL: Legal replay request submitted. RequestId: {RequestId}",
                legalRequest.RequestId);

            return legalRequest;
        }

        public async Task<LegalReplayResult> ProcessRequestAsync(string requestId, CancellationToken ct = default)
        {
            if (!_requestsById.TryGetValue(requestId, out var request))
            {
                return new LegalReplayResult
                {
                    Success = false,
                    RequestId = requestId,
                    ErrorMessage = $"Request {requestId} not found"
                };
            }

            _logger.LogInformation("IFICH_LEGAL: Processing legal replay request {RequestId}", requestId);

            var now = DateTime.UtcNow;
            request.Status = "PROCESSING";
            request.ProcessedAt = now;

            var entries = new List<EvidenceRegistryEntry>();

            if (!string.IsNullOrEmpty(request.KoreId))
            {
                var koreIdEntries = await _evidenceRegistry.GetEntriesForKoreIdAsync(request.KoreId, ct);
                entries.AddRange(FilterEntriesByRequest(koreIdEntries, request));
            }

            request.Status = "COMPLETED";
            request.EntriesFound = entries.Count;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = request.KoreId ?? requestId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "LEGAL_REPLAY_REQUEST_PROCESSED",
                    request.RequestId,
                    request.EntriesFound,
                    request.ProcessedAt,
                    request.Status
                }),
                RecordedBy = "IFICH_LEGAL_REPLAY"
            }, ct);

            _logger.LogInformation(
                "IFICH_LEGAL: Legal replay request processed. RequestId: {RequestId}, Entries: {Count}",
                requestId, entries.Count);

            return new LegalReplayResult
            {
                Success = true,
                RequestId = requestId,
                Entries = entries,
                TotalEntries = entries.Count,
                ProcessedAt = now
            };
        }

        public Task<LegalReplayRequest?> GetRequestAsync(string requestId, CancellationToken ct = default)
        {
            _requestsById.TryGetValue(requestId, out var request);
            return Task.FromResult(request); // Production: sync result wrapped
        }

        public async Task<CourtAdmissibleExport> ExportForCourtAsync(
            string requestId,
            ExportForCourtRequest exportRequest,
            CancellationToken ct = default)
        {
            if (!_requestsById.TryGetValue(requestId, out var legalRequest))
            {
                throw new InvalidOperationException($"Legal replay request {requestId} not found");
            }

            if (legalRequest.Status != "COMPLETED")
            {
                throw new InvalidOperationException($"Request must be processed before export. Current status: {legalRequest.Status}");
            }

            _logger.LogInformation(
                "IFICH_LEGAL: Exporting court-admissible evidence for request {RequestId}",
                requestId);

            var sequence = Interlocked.Increment(ref _exportSequence);
            var now = DateTime.UtcNow;

            var entries = new List<EvidenceRegistryEntry>();
            if (!string.IsNullOrEmpty(legalRequest.KoreId))
            {
                var koreIdEntries = await _evidenceRegistry.GetEntriesForKoreIdAsync(legalRequest.KoreId, ct);
                entries.AddRange(FilterEntriesByRequest(koreIdEntries, legalRequest));
            }

            var exportContent = GenerateCourtAdmissibleContent(legalRequest, entries, exportRequest);
            var exportHash = GenerateExportHash(exportContent, now);
            var lickSignature = GenerateLickSignature($"EXP-{sequence}", exportHash, now);

            using var expRng = RandomNumberGenerator.Create();
            var expIdBytes = new byte[16];
            expRng.GetBytes(expIdBytes);

            var export = new CourtAdmissibleExport
            {
                Id = new Guid(expIdBytes),
                ExportId = $"IFICH-EXP-{sequence:D12}",
                LegalReplayRequestId = legalRequest.Id,
                CourtReference = exportRequest.CourtReference,
                Jurisdiction = exportRequest.Jurisdiction,
                ExportFormat = exportRequest.ExportFormat,
                ExportContent = exportContent,
                ExportHash = exportHash,
                CertifiedBy = exportRequest.CertifiedBy,
                CertificationStatement = exportRequest.CertificationStatement,
                CertifiedAt = now,
                LickSignature = lickSignature,
                Metadata = exportRequest.Metadata
            };

            _exportsById[export.ExportId] = export;
            legalRequest.ExportId = export.ExportId;

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.AUDIT_TRAIL,
                KoreId = legalRequest.KoreId ?? requestId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "COURT_ADMISSIBLE_EXPORT_GENERATED",
                    export.Id,
                    export.ExportId,
                    export.CourtReference,
                    export.Jurisdiction,
                    export.ExportFormat,
                    export.ExportHash,
                    export.CertifiedBy,
                    export.CertifiedAt,
                    export.LickSignature,
                    EntriesIncluded = entries.Count,
                    Statement = "COURT-ADMISSIBLE EVIDENCE EXPORT CERTIFIED BY IFICH"
                }),
                RecordedBy = "IFICH_LEGAL_REPLAY",
                AnchorImmediately = true,
                AnchorChain = "KoreChain"
            }, ct);

            _logger.LogInformation(
                "IFICH_LEGAL: Court-admissible export generated. ExportId: {ExportId}, Hash: {Hash}",
                export.ExportId, export.ExportHash);

            return export;
        }

        public Task<CourtAdmissibleExport?> GetExportAsync(string exportId, CancellationToken ct = default)
        {
            _exportsById.TryGetValue(exportId, out var export);
            return Task.FromResult(export); // Production: sync result wrapped
        }

        #region Private Methods

        private static List<EvidenceRegistryEntry> FilterEntriesByRequest(
            List<EvidenceRegistryEntry> entries,
            LegalReplayRequest request)
        {
            var filtered = entries.AsEnumerable();

            if (request.FromDate.HasValue)
            {
                filtered = filtered.Where(e => e.RecordedAt >= request.FromDate.Value);
            }

            if (request.ToDate.HasValue)
            {
                filtered = filtered.Where(e => e.RecordedAt <= request.ToDate.Value);
            }

            if (request.EvidenceTypes.Count > 0)
            {
                filtered = filtered.Where(e => request.EvidenceTypes.Contains(e.EvidenceType));
            }

            return filtered.OrderBy(e => e.SequenceNumber).ToList();
        }

        private static string GenerateCourtAdmissibleContent(
            LegalReplayRequest request,
            List<EvidenceRegistryEntry> entries,
            ExportForCourtRequest exportRequest)
        {
            var content = new StringBuilder();

            content.AppendLine("================================================================================");
            content.AppendLine("IFICH - FINANCIAL & INFORMATION CLEARING HOUSE");
            content.AppendLine("COURT-ADMISSIBLE EVIDENCE EXPORT");
            content.AppendLine("================================================================================");
            content.AppendLine();
            content.AppendLine($"Court Reference: {exportRequest.CourtReference}");
            content.AppendLine($"Jurisdiction: {exportRequest.Jurisdiction}");
            content.AppendLine($"Export Date: {DateTime.UtcNow:O}");
            content.AppendLine();
            content.AppendLine("--------------------------------------------------------------------------------");
            content.AppendLine("REQUEST DETAILS");
            content.AppendLine("--------------------------------------------------------------------------------");
            content.AppendLine($"Request ID: {request.RequestId}");
            content.AppendLine($"Requestor: {request.RequestorId} ({request.RequestorType})");
            content.AppendLine($"Purpose: {request.Purpose}");
            content.AppendLine($"Legal Basis: {request.LegalBasis}");
            content.AppendLine($"KoreID: {request.KoreId}");
            content.AppendLine($"UETR: {request.Uetr}");
            content.AppendLine($"Date Range: {request.FromDate:O} to {request.ToDate:O}");
            content.AppendLine();
            content.AppendLine("--------------------------------------------------------------------------------");
            content.AppendLine("EVIDENCE ENTRIES");
            content.AppendLine("--------------------------------------------------------------------------------");
            content.AppendLine();

            foreach (var entry in entries)
            {
                content.AppendLine($"Entry ID: {entry.EntryId}");
                content.AppendLine($"Sequence: {entry.SequenceNumber}");
                content.AppendLine($"Type: {entry.EvidenceType}");
                content.AppendLine($"Recorded At: {entry.RecordedAt:O}");
                content.AppendLine($"Recorded By: {entry.RecordedBy}");
                content.AppendLine($"Evidence Hash: {entry.EvidenceHash}");
                content.AppendLine($"Chain Hash: {entry.ChainHash}");
                content.AppendLine($"LICK Signature: {entry.LickSignature}");
                content.AppendLine($"Anchored: {entry.IsAnchored}");
                if (entry.IsAnchored)
                {
                    content.AppendLine($"Anchor Hash: {entry.AnchorHash}");
                    content.AppendLine($"Anchor Chain: {entry.AnchorChain}");
                }
                content.AppendLine();
                content.AppendLine("Payload:");
                content.AppendLine(entry.EvidencePayload);
                content.AppendLine();
                content.AppendLine("--------------------------------------------------------------------------------");
            }

            content.AppendLine();
            content.AppendLine("================================================================================");
            content.AppendLine("CERTIFICATION");
            content.AppendLine("================================================================================");
            content.AppendLine();
            content.AppendLine($"Certified By: {exportRequest.CertifiedBy}");
            content.AppendLine();
            content.AppendLine("Certification Statement:");
            content.AppendLine(exportRequest.CertificationStatement);
            content.AppendLine();
            content.AppendLine("This document has been generated by IFICH (Financial & Information Clearing House)");
            content.AppendLine("and represents the canonical truth of the financial events described herein.");
            content.AppendLine();
            content.AppendLine("IFICH is the single neutral truth engine for the Kore Nation financial system.");
            content.AppendLine("No financial event is legally or economically real unless IFICH has recognised");
            content.AppendLine("and published it. Everything else is opinion.");
            content.AppendLine();
            content.AppendLine("Kore Collective (Pty) Ltd - Registration Number: 2020/118214/07");
            content.AppendLine("================================================================================");

            return content.ToString();
        }

        private static string GenerateRequestHash(SubmitLegalReplayRequest request, DateTime timestamp, long sequence)
        {
            var payload = $"{request.RequestorId}|{request.KoreId}|{request.Purpose}|{timestamp:O}|{sequence}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateExportHash(string content, DateTime timestamp)
        {
            var payload = $"{content}|{timestamp:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static byte[]? _cachedHmacKeyBytes;
        private static readonly object _hmacKeyLock = new();

        private static byte[] GetHmacKeyBytes()
        {
            if (_cachedHmacKeyBytes is not null) return _cachedHmacKeyBytes;
            lock (_hmacKeyLock)
            {
                if (_cachedHmacKeyBytes is not null) return _cachedHmacKeyBytes;
                var key = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                    ?? throw new InvalidOperationException("[PRODUCTION-ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required.");
                _cachedHmacKeyBytes = Encoding.UTF8.GetBytes(key);
                return _cachedHmacKeyBytes;
            }
        }

        private static string GenerateLickSignature(string id, string hash, DateTime timestamp)
        {
            var payload = $"IFICH_LEGAL|{id}|{hash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(GetHmacKeyBytes());
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        #endregion
    }
}
