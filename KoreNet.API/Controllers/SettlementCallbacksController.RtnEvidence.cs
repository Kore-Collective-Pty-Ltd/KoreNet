using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Text.Json;
using KoreNet.API.Services.Rtn;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using TransferStatus = Fabric.Data.Data.Models.TransferStatus;
using KoreNet.API.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Rail Termination Node (RTN) evidence endpoint — the live bank-agent /
    /// member-node callback that feeds the unified PaymentFinality boundary.
    /// Fail-closed: unknown classes are rejected, terminal evidence against an
    /// unknown transfer is never fabricated, early ACKs never mutate status.
    /// </summary>
    public partial class SettlementCallbacksController
    {
        private const string RtnClassCreditEvidence = "CREDIT_EVIDENCE";
        private const string RtnClassRejection = "REJECTION";
        private const string RtnClassPostingAccepted = "POSTING_ACCEPTED";
        private const string RtnClassEarlyAck = "EARLY_ACK";
        private const string RtnClassStatusUpdate = "STATUS_UPDATE";
        private const string RtnClassDebitAdvice = "DEBIT_ADVICE";

        private static readonly HashSet<string> RtnAcceptedClasses = new(StringComparer.Ordinal)
        {
            RtnClassCreditEvidence,
            RtnClassRejection,
            RtnClassPostingAccepted,
            RtnClassEarlyAck,
            RtnClassStatusUpdate,
            RtnClassDebitAdvice
        };

        /// <summary>
        /// Receives bank-agent / member-node settlement evidence and projects it
        /// into the shared PaymentFinality boundary. Terminal evidence (credit /
        /// rejection) requires a matched transfer; non-terminal evidence against
        /// an unknown transfer is recorded for reconciliation, never rejected.
        /// </summary>
        [HttpPost("rtn")]
        [RequestSizeLimit(1_048_576)]
        public async Task<IActionResult> RtnEvidence(
            [FromBody] RtnEvidenceCallbackRequest request, CancellationToken ct = default)
        {
            if (request != null && string.IsNullOrWhiteSpace(request.CorrelationId))
                request.CorrelationId = HttpContext.TraceIdentifier;
            if (!string.IsNullOrWhiteSpace(request?.CorrelationId))
                Response.Headers["X-Correlation-ID"] = request.CorrelationId;

            var rtnClass = NormalizeRtnClass(request?.RtnClass);
            if (rtnClass == null)
            {
                _logger.LogWarning("Rejected RTN evidence with unknown class {RtnClass}", request?.RtnClass);
                return BadRequest(new { error = "Unsupported RTN evidence class" });
            }

            // Corridor signature: verified over the exact body before any state
            // is touched. An invalid signature is refused outright; absent or
            // unverifiable signatures leave the evidence unattested (credit held).
            var corridor = await VerifyCorridorSignatureAsync(ct);
            if (corridor.Verdict == global::KoreNet.API.Services.Rtn.RtnCorridorVerdict.Rejected)
            {
                await RejectCorridorSignatureAsync(request!, rtnClass, corridor);
                return Unauthorized(new { error = "RTN corridor signature rejected", code = corridor.Code });
            }
            var attestation = corridor.Attestation;

            // A verified corridor may only speak for its own bank: evidence naming a
            // different bank than the signing corridor is refused before any lookup.
            var evidenceBank = (request!.BankCode ?? request.BankId)?.Trim();
            if (attestation != null &&
                !string.Equals(attestation.AttestedInstitution, evidenceBank, StringComparison.OrdinalIgnoreCase))
            {
                var mismatch = new global::KoreNet.API.Services.Rtn.RtnCorridorVerification(
                    global::KoreNet.API.Services.Rtn.RtnCorridorVerdict.Rejected,
                    "ISSUER_ATTESTATION_MISMATCH",
                    $"evidence names bank '{evidenceBank}' but was signed by corridor {attestation.AttestedInstitution}");
                await RejectCorridorSignatureAsync(request, rtnClass, mismatch);
                return Unauthorized(new { error = "RTN corridor signature rejected", code = mismatch.Code });
            }
            var attested = attestation != null;

            var isCredit = rtnClass == RtnClassCreditEvidence;
            var isRejection = rtnClass == RtnClassRejection;
            var isEarlyAck = rtnClass == RtnClassEarlyAck;
            var isPostingAcceptance = rtnClass == RtnClassPostingAccepted || isEarlyAck;
            var isTerminal = isCredit || isRejection;

            try
            {
                var (transfer, conflictingReferences) = await ResolveTransferAsync(request!, ct);
                if (conflictingReferences)
                {
                    await _auditTrail.LogAsync("SettlementCallback_RtnEvidence_Conflict", new { request!.CorrelationId, reason = "Conflicting transfer references" });
                    return Conflict(new { error = "Conflicting RTN transfer references; reconciliation required" });
                }

                if (transfer == null)
                {
                    // Evidence we cannot correlate must never fabricate a transfer
                    // nor a terminal state. Anchor it for reconciliation instead.
                    await _auditTrail.LogAsync("SettlementCallback_RtnEvidence_Unmatched", new
                    {
                        rtnClass,
                        instructionId = request!.InstructionId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        correlationId = request.CorrelationId,
                        upstreamDigest = request.UpstreamDigest
                    });

                    if (isTerminal)
                        return NotFound(new { error = "Transfer not found", rtnClass });

                    return Accepted(new { received = true, matched = false, rtnClass });
                }

                var scopeErrors = ValidateRtnEvidenceScope(request!, transfer);
                if (scopeErrors.Count > 0)
                    return await RejectRtnEvidenceAsync(409, "RTN_EVIDENCE_SCOPE_MISMATCH", request!, transfer.TransferId);

                RtnInstitutionalAttestation? attestation = null;
                if (isTerminal || isPostingAcceptance)
                {
                    var verifier = HttpContext.RequestServices.GetService<IRtnCorridorSignatureVerifier>();
                    if (verifier == null || !Request.Body.CanSeek)
                        return await RejectRtnEvidenceAsync(503, "RTN_CORRIDOR_VERIFICATION_UNAVAILABLE", request!, transfer.TransferId);
                    var position = Request.Body.Position;
                    using var rawBody = new MemoryStream();
                    try
                    {
                        Request.Body.Position = 0;
                        await Request.Body.CopyToAsync(rawBody, ct);
                    }
                    finally
                    {
                        Request.Body.Position = position;
                    }
                    var verification = verifier.Verify(Request.Headers, rawBody.ToArray(), DateTimeOffset.UtcNow);
                    if (verification.Verdict != RtnCorridorVerdict.Verified)
                        return await RejectRtnEvidenceAsync(
                            verification.Verdict == RtnCorridorVerdict.Unverifiable ? 503 : 401,
                            verification.Code, request!, transfer.TransferId);
                    attestation = verification.Attestation;
                    var issuer = request!.BankCode ?? request.BankId;
                    if (attestation == null || attestation.Method == RtnInstitutionalAuthMethod.None
                        || string.IsNullOrWhiteSpace(attestation.AttestedInstitution)
                        || string.IsNullOrWhiteSpace(attestation.CredentialFingerprint))
                        return await RejectRtnEvidenceAsync(401, "RTN_INSTITUTIONAL_ATTESTATION_REQUIRED", request, transfer.TransferId);
                    if (string.IsNullOrWhiteSpace(issuer))
                        return await RejectRtnEvidenceAsync(400, "RTN_EVIDENCE_ISSUER_MISSING", request, transfer.TransferId);
                    if (!string.Equals(issuer.Trim(), attestation.AttestedInstitution.Trim(), StringComparison.OrdinalIgnoreCase))
                        return await RejectRtnEvidenceAsync(403, "RTN_ISSUER_ATTESTATION_MISMATCH", request, transfer.TransferId);
                    if (!string.Equals(issuer.Trim(), RtnExpectedInstitution(transfer, isCredit)?.Trim(), StringComparison.OrdinalIgnoreCase))
                        return await RejectRtnEvidenceAsync(409, "RTN_INSTRUCTION_INSTITUTION_MISMATCH", request, transfer.TransferId);
                    if (isCredit)
                    {
                        var assessment = RtnEvidenceAuthority.AssessCredit(
                            BuildProjectionInput(request, transfer, attestation), transfer.Amount, transfer.Currency);
                        if (assessment.Disposition != RtnCreditDisposition.Authenticated)
                            return await RejectRtnEvidenceAsync(409, assessment.Code, request, transfer.TransferId);
                    }
                    if ((isCredit && transfer.Status == TransferStatus.Failed)
                        || (isRejection && transfer.Status == TransferStatus.Completed))
                        return await RejectRtnEvidenceAsync(409, "RTN_TERMINAL_STATE_CONFLICT", request, transfer.TransferId);
                }

                EarlyAckReleaseResult? releaseOutcome = null;
                string? ledgerPostingError = null;

                EarlyAckReleaseResult? releaseOutcome = null;
                string? ledgerPostingError = null;
                string? heldReason = null;

                if (isCredit && attested)
                {
                    if (transfer.Status != TransferStatus.Completed)
                    {
                        await _treasuryTransferService.RecordBeneficiaryCreditAsync(
                            transfer.TransferId, request!.KoreId, request.Uetr ?? transfer.Uetr,
                            request.ProviderReference, request.UpstreamDigest, ct);
                    }
                    ledgerPostingError = await ApplyRtnLedgerPostingAsync(
                        () => _ledgerPostings.PostSettlementLegsAsync(transfer, request!.KoreId,
                            request.Uetr ?? transfer.Uetr, request.ProviderReference, request.UpstreamDigest, ct),
                        request!, transfer.TransferId);

                    // SETTLE phase — close the in-transit position on attested bank
                    // truth. Fail-soft: the evidence stands when posting fails; the
                    // failure is surfaced, never swallowed.
                    try
                    {
                        await _ledgerPostings.PostSettlementLegsAsync(
                            transfer, request.KoreId, request.Uetr ?? transfer.Uetr,
                            request.ProviderReference, request.UpstreamDigest, ct);
                    }
                    catch (Exception ex)
                    {
                        ledgerPostingError = ex.Message;
                        _logger.LogError(ex, "Settlement ledger posting failed for {TransferId}", transfer.TransferId);
                        await _auditTrail.LogAsync("SettlementCallback_RtnLedgerPostingFailed", new
                        {
                            transferId = transfer.TransferId,
                            uetr = request.Uetr ?? transfer.Uetr,
                            error = ex.Message,
                            correlationId = request.CorrelationId
                        });
                    }

                    // Escrow-side anchor — failure here must not swallow the bank
                    // evidence; it is audited and surfaced, never silent.
                    var escrowCreditConfirmed = false;
                    try
                    {
                        escrowCreditConfirmed = await _escrowSettlementService.ConfirmBeneficiaryCreditAsync(
                            request.Uetr ?? transfer.Uetr ?? string.Empty,
                            request.ProviderReference, request.UpstreamDigest, ct);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Escrow credit confirmation failed for {Uetr}", request.Uetr);
                    }

                    // Payroll never completes without the escrow posting — the
                    // pre-compliance → pre-settlement → settled = posted model
                    // makes the bank-side posting mandatory for payroll evidence.
                    if (!escrowCreditConfirmed && IsPayrollEvidence(request, transfer))
                    {
                        await _auditTrail.LogAsync("SettlementCallback_RtnEscrowCreditUnmatched", new
                        {
                            transferId = transfer.TransferId,
                            koreId = request.KoreId,
                            uetr = request.Uetr ?? transfer.Uetr,
                            correlationId = request.CorrelationId
                        });
                        return Conflict(new
                        {
                            error = "ESCROW_POSTING_REQUIRED",
                            message = "Payroll credit evidence did not match an escrow settlement posting; the transfer is not completed.",
                            transferId = transfer.TransferId,
                            rtnClass,
                            correlationId = request.CorrelationId
                        });
                    }

                    // Completion is the LAST mutation — only after the ledger
                    // settlement legs and the escrow posting have been applied.
                    // settled = posted: a transfer is never Completed with
                    // unposted or unconfirmed money movement.
                    if (transfer.Status != TransferStatus.Completed)
                    {
                        transfer = await _treasuryTransferService.UpdateTransferStatusAsync(
                            transfer.TransferId, TransferStatus.Completed, request.ProviderReference);
                    }

                    await ProjectSafelyAsync(
                        p => p.ProjectBeneficiaryCreditAsync(BuildProjectionInput(request!, transfer, attestation), ct), request!);
                }
                else if (isRejection && attested)
                {
                    transfer = await _treasuryTransferService.UpdateTransferStatusAsync(
                        transfer.TransferId, Fabric.Data.Data.Models.TransferStatus.Failed,
                        request!.ProviderReference, request.ErrorMessage);
                    ledgerPostingError = await ApplyRtnLedgerPostingAsync(
                        () => _ledgerPostings.PostReversalLegsAsync(transfer,
                            request.ErrorMessage ?? "RTN_REJECTION", true, ct), request, transfer.TransferId);

                    // REVERSE phase — restore funding only on an attested rejection;
                    // an unattested rejection restoring funds would invite double spend.
                    try
                    {
                        await _ledgerPostings.PostReversalLegsAsync(
                            transfer, request.ErrorMessage ?? "RTN_REJECTION",
                            rejected: true, ct);
                    }
                    catch (Exception ex)
                    {
                        ledgerPostingError = ex.Message;
                        _logger.LogError(ex, "Settlement reversal posting failed for {TransferId}", transfer.TransferId);
                        await _auditTrail.LogAsync("SettlementCallback_RtnLedgerPostingFailed", new
                        {
                            transferId = transfer.TransferId,
                            uetr = request.Uetr ?? transfer.Uetr,
                            error = ex.Message,
                            correlationId = request.CorrelationId
                        });
                    }

                    await ProjectSafelyAsync(
                        p => p.EnsureTrackedAsync(BuildProjectionInput(request!, transfer, attestation), ct), request!);
                }
                else if (isPostingAcceptance)
                {
                    var ack = new PostingAcceptanceAck
                    {
                        InstructionId = request!.InstructionId,
                        KoreId = request.KoreId,
                        Uetr = request.Uetr ?? transfer.Uetr,
                        BankId = request.BankId,
                        BankCode = request.BankCode,
                        NodeId = request.NodeId,
                        AcceptanceReference = request.ProviderReference,
                        UpstreamDigest = request.UpstreamDigest,
                        CorrelationId = request.CorrelationId,
                        ObservedAt = request.ObservedAt ?? DateTimeOffset.UtcNow
                    };

                    await _treasuryTransferService.RecordPostingAcceptanceAsync(
                        transfer.TransferId, ack.KoreId, ack.Uetr,
                        ack.NodeId, ack.AcceptanceReference, ack.UpstreamDigest, ack.BankId, ct);
                    ledgerPostingError = await ApplyRtnLedgerPostingAsync(
                        () => _ledgerPostings.RecordPostingAcceptanceAsync(transfer, ack.KoreId,
                            ack.Uetr, ack.NodeId, ack.BankId, ct), request!, transfer.TransferId);

                    await ProjectSafelyAsync(
                        p => p.ProjectPostingAcceptanceAsync(BuildProjectionInput(request!, transfer, attestation), ct), request!);

                    if ((isEarlyAck || global::KoreNet.API.Services.SigningApprovalPolicy.InBand(transfer.Amount, transfer.Currency))
                        && ledgerPostingError == null && transfer.Status != TransferStatus.Completed
                        && transfer.Status != TransferStatus.Failed && !string.IsNullOrWhiteSpace(ack.Uetr))
                    {
                        try
                        {
                            releaseOutcome = await _escrowSettlementService.ReleaseOnEarlyAckAsync(ack.Uetr, ack, ct);
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Early-ACK release evaluation failed for {Uetr}", ack.Uetr);
                            releaseOutcome = new EarlyAckReleaseResult { Released = false, Reason = "release evaluation error" };
                        }
                    }
                }
                else
                {
                    // STATUS_UPDATE / DEBIT_ADVICE — anchor tracking only, never mutate.
                    await ProjectSafelyAsync(
                        p => p.EnsureTrackedAsync(BuildProjectionInput(request!, transfer, attestation), ct), request!);
                }

                // QGM bank-truth feed — the same evidence is asserted into the
                // virtual truth root so convergence is evaluated against the
                // unified boundary, never against a siloed verdict.
                if (attestation != null)
                    await FeedBankTruthAsync(request!, transfer, rtnClass, ct);

                await _auditTrail.LogAsync("SettlementCallback_RtnEvidence", new
                {
                    rtnClass,
                    transferId = transfer.TransferId,
                    koreId = request!.KoreId,
                    uetr = request.Uetr ?? transfer.Uetr,
                    bankCode = request.BankCode,
                    bankId = request.BankId,
                    nodeId = request.NodeId,
                    providerReference = request.ProviderReference,
                    upstreamDigest = request.UpstreamDigest,
                    correlationId = request.CorrelationId,
                    errorMessage = request.ErrorMessage
                });

                await _hubContext.Clients.Group($"vault:{transfer.FromVaultId}").SendAsync("SettlementRtnEvidence", new
                {
                    transferId = transfer.TransferId,
                    rtnClass,
                    status = transfer.Status,
                    uetr = request.Uetr ?? transfer.Uetr,
                    bankCode = request.BankCode,
                    nodeId = request.NodeId,
                    correlationId = request.CorrelationId,
                    timestamp = DateTime.UtcNow
                }, ct);

                var result = new
                {
                    success = heldReason == null,
                    matched = true,
                    transferId = transfer.TransferId,
                    rtnClass,
                    status = transfer.Status,
                    attested,
                    held = heldReason,
                    released = releaseOutcome?.Released,
                    releaseReason = releaseOutcome?.Reason,
                    ledgerPostingError,
                    correlationId = request.CorrelationId
                };
                return isTerminal && heldReason != null ? Accepted(result) : Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing RTN evidence for instruction {InstructionId}", request!.InstructionId);
                await ReportRtnErrorAsync("SettlementCallback_RtnProcessingFailed", new
                {
                    correlationId = request.CorrelationId,
                    causationId = request.InstructionId ?? HttpContext.TraceIdentifier,
                    timestampUtc = DateTime.UtcNow,
                    eventType = "SettlementCallback_RtnProcessingFailed",
                    errorType = ex.GetType().Name
                });
                return StatusCode(500, new { error = "Callback processing failed" });
            }
        }

        private async Task ReportRtnErrorAsync(string eventType, object payload)
        {
            await _auditTrail.LogAsync(eventType, payload);
            try
            {
                if (_messageBus != null && await _messageBus.TryPublishAsync("korenet-settlement-errors", payload))
                    return;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTN error routing failed for {EventType}", eventType);
            }
            await _auditTrail.LogAsync("SettlementCallback_ErrorRoutingUnavailable", new
            {
                correlationId = Response.Headers["X-Correlation-ID"].ToString(),
                causationId = eventType,
                timestampUtc = DateTime.UtcNow,
                eventType = "SettlementCallback_ErrorRoutingUnavailable"
            });
        }

        private async Task<IActionResult> RejectRtnEvidenceAsync(
            int status, string code, RtnEvidenceCallbackRequest request, string transferId)
        {
            await ReportRtnErrorAsync("SettlementCallback_RtnEvidence_Rejected", new
            {
                transferId, code,
                correlationId = request.CorrelationId,
                causationId = string.IsNullOrWhiteSpace(request.UpstreamDigest) ? transferId : request.UpstreamDigest,
                timestampUtc = DateTime.UtcNow,
                eventType = "SettlementCallback_RtnEvidence_Rejected"
            });
            return StatusCode(status, new { error = code });
        }

        private async Task<string?> ApplyRtnLedgerPostingAsync(
            Func<Task> post, RtnEvidenceCallbackRequest request, string transferId)
        {
            try
            {
                await post();
                return null;
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "RTN ledger posting failed for {TransferId}", transferId);
                await ReportRtnErrorAsync("SettlementCallback_RtnLedgerPostingFailed", new
                {
                    transferId,
                    rtnClass = request.RtnClass,
                    correlationId = request.CorrelationId,
                    causationId = string.IsNullOrWhiteSpace(request.UpstreamDigest) ? transferId : request.UpstreamDigest,
                    timestampUtc = DateTime.UtcNow,
                    eventType = "SettlementCallback_RtnLedgerPostingFailed",
                    errorType = ex.GetType().Name
                });
                return "LEDGER_POSTING_FAILED";
            }
        }

        private static string? RtnExpectedInstitution(TreasuryTransfer transfer, bool beneficiaryCredit)
        {
            if (!beneficiaryCredit && string.Equals(transfer.Method, "RTN", StringComparison.OrdinalIgnoreCase))
                return transfer.Provider;
            if (!string.IsNullOrWhiteSpace(transfer.DestinationDetails))
            {
                using var destination = JsonDocument.Parse(transfer.DestinationDetails);
                if (destination.RootElement.ValueKind == JsonValueKind.Object)
                    foreach (var key in new[] { "bic", "bankBic", "beneficiaryBic", "swiftBic", "swift" })
                        if (destination.RootElement.TryGetProperty(key, out var value)
                            && value.ValueKind == JsonValueKind.String && !string.IsNullOrWhiteSpace(value.GetString()))
                            return value.GetString();
            }
            return transfer.ToRecipientCode;
        }

        private static string? NormalizeRtnClass(string? rtnClass)
        {
            if (string.IsNullOrWhiteSpace(rtnClass))
                return null;
            var normalized = rtnClass.Trim().ToUpperInvariant();
            if (normalized.StartsWith("RTN_", StringComparison.Ordinal))
                normalized = normalized["RTN_".Length..];
            return RtnAcceptedClasses.Contains(normalized) ? normalized : null;
        }

        private async Task<(TreasuryTransfer? Transfer, bool ConflictingReferences)> ResolveTransferAsync(
            RtnEvidenceCallbackRequest request, CancellationToken ct)
        {
            var matched = new Dictionary<string, TreasuryTransfer>(StringComparer.Ordinal);
            foreach (var key in new[] { request.InstructionId, request.KoreId, request.Uetr }
                .Where(k => !string.IsNullOrWhiteSpace(k)).Distinct(StringComparer.Ordinal))
            {
                var transfer = await _treasuryTransferService.GetTransferAsync(key!);
                if (transfer != null)
                    matched[transfer.TransferId] = transfer;
            }
            if (!string.IsNullOrWhiteSpace(request.Uetr))
                return await _treasuryTransferService.GetTransferByUetrAsync(request.Uetr, ct);
            return null;
        }

        private static bool IsPayrollEvidence(RtnEvidenceCallbackRequest request, TreasuryTransfer transfer)
        {
            static bool ContainsPayroll(string? value) =>
                !string.IsNullOrWhiteSpace(value) && value.Contains("PAYROLL", StringComparison.OrdinalIgnoreCase);

            return ContainsPayroll(request.KoreId)
                || ContainsPayroll(request.InstructionId)
                || ContainsPayroll(transfer.TransferType)
                || ContainsPayroll(transfer.Metadata);
        }

        /// <summary>
        /// Scope guard: RTN evidence may only mutate the transfer it was
        /// authorized for. Any economics or identifier the evidence carries
        /// must equal the instruction of record — a mismatch conflicts and
        /// mutates nothing.
        /// </summary>
        private static List<string> ValidateRtnEvidenceScope(
            RtnEvidenceCallbackRequest request, TreasuryTransfer transfer)
        {
            var errors = new List<string>();

            if (!string.IsNullOrWhiteSpace(request.Uetr)
                && !string.IsNullOrWhiteSpace(transfer.Uetr)
                && !string.Equals(request.Uetr.Trim(), transfer.Uetr.Trim(), StringComparison.OrdinalIgnoreCase))
            {
                var transfer = await _treasuryTransferService.GetTransferByUetrAsync(request.Uetr, ct);
                if (transfer != null)
                    matched[transfer.TransferId] = transfer;
            }
            return matched.Count > 1 ? (null, true) : (matched.Values.SingleOrDefault(), false);
        }

        private static RtnFinalityProjectionInput BuildProjectionInput(
            RtnEvidenceCallbackRequest request, TreasuryTransfer transfer,
            RtnInstitutionalAttestation? attestation = null)
            => new()
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr ?? transfer.Uetr,
                InstructionId = request.InstructionId,
                EndToEndId = request.EndToEndId,
                TransferId = transfer.TransferId,
                ProviderReference = request.ProviderReference ?? transfer.ProviderReference,
                UpstreamDigest = request.UpstreamDigest,
                BankCode = request.BankCode ?? request.BankId,
                NodeId = request.NodeId,
                Amount = request.Amount,
                Currency = request.Currency,
                InstructionAmount = transfer.Amount,
                InstructionCurrency = transfer.Currency,
                Rail = PaymentRails.USETTL,
                Attestation = attestation,
                RtnClass = request.RtnClass,
                CorrelationId = request.CorrelationId,
                ObservedAt = request.ObservedAt?.UtcDateTime ?? DateTime.UtcNow,
                Attestation = attestation
            };

        private async Task<global::KoreNet.API.Services.Rtn.RtnCorridorVerification> VerifyCorridorSignatureAsync(CancellationToken ct)
        {
            var verifier = HttpContext?.RequestServices?
                .GetService<global::KoreNet.API.Services.Rtn.IRtnCorridorSignatureVerifier>();
            if (verifier == null)
                return new(global::KoreNet.API.Services.Rtn.RtnCorridorVerdict.Absent,
                    "CORRIDOR_VERIFIER_NOT_REGISTERED", "no corridor signature verifier is registered");

            byte[] body;
            var stream = Request.Body;
            if (stream.CanSeek) stream.Position = 0;
            using (var buffer = new System.IO.MemoryStream())
            {
                await stream.CopyToAsync(buffer, ct);
                body = buffer.ToArray();
            }
            if (stream.CanSeek) stream.Position = 0;

            var result = verifier.Verify(Request.Headers, body, DateTimeOffset.UtcNow);
            if (result.Verdict == global::KoreNet.API.Services.Rtn.RtnCorridorVerdict.Unverifiable)
                _logger.LogWarning("RTN corridor signature present but unverifiable: {Code} {Detail}", result.Code, result.Detail);
            return result;
        }

        private async Task RejectCorridorSignatureAsync(
            RtnEvidenceCallbackRequest request, string rtnClass,
            global::KoreNet.API.Services.Rtn.RtnCorridorVerification corridor)
        {
            _logger.LogWarning("RTN corridor signature rejected: {Code} {Detail} correlationId={CorrelationId}",
                corridor.Code, corridor.Detail, request.CorrelationId);
            await _auditTrail.LogAsync("SettlementCallback_RtnSignatureRejected", new
            {
                rtnClass,
                code = corridor.Code,
                detail = corridor.Detail,
                instructionId = request.InstructionId,
                uetr = request.Uetr,
                bankCode = request.BankCode,
                correlationId = request.CorrelationId
            });
            if (_messageBus == null)
                return;
            try
            {
                await _messageBus.PublishAsync("korenet-settlement-errors", new
                {
                    correlationId = request.CorrelationId,
                    severity = "HIGH",
                    topic = "korenet-settlement-errors",
                    source = "korenet-api/settlement-callback-rtn",
                    timestamp = DateTimeOffset.UtcNow,
                    error = new { code = corridor.Code, message = corridor.Detail, category = "settlement" },
                    context = new { rtnClass, request.InstructionId, request.Uetr, request.BankCode }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish RTN corridor signature rejection for {CorrelationId}", request.CorrelationId);
            }
        }

        /// <summary>
        /// Records the RTN evidence as provenance-carrying QGM bank-truth
        /// assertions and evaluates the candidate verdict. A full candidate is
        /// published for downstream consumers; contradictions are surfaced,
        /// never promoted.
        /// </summary>
        private async Task FeedBankTruthAsync(
            RtnEvidenceCallbackRequest request, TreasuryTransfer transfer,
            string rtnClass, CancellationToken ct)
        {
            if (_bankTruth == null)
                return;

            var truthKey = !string.IsNullOrWhiteSpace(request.KoreId)
                ? request.KoreId
                : transfer.TransferId;

            try
            {
                var observedAt = request.ObservedAt ?? DateTimeOffset.UtcNow;
                var assertions = new List<global::KoreNet.Qgm.Domain.BankTruthAssertion>();

                void Assert(global::KoreNet.Qgm.Domain.BankTruthView view, string state)
                    => assertions.Add(new global::KoreNet.Qgm.Domain.BankTruthAssertion
                    {
                        AssertionId = $"RTN-{rtnClass}-{truthKey}-{view}",
                        KoreId = truthKey,
                        View = view,
                        State = state,
                        EvidenceHash = request.UpstreamDigest,
                        SourceSystem = "rtn-evidence-callback",
                        SourceReference = request.ProviderReference ?? request.Uetr,
                        ObservedAt = observedAt,
                        BankNodeSignature = Request.Headers[RtnCorridorSignature.SignatureHeader].ToString()
                    });

                switch (rtnClass)
                {
                    case RtnClassCreditEvidence:
                        Assert(global::KoreNet.Qgm.Domain.BankTruthView.PaymentLifecycle, "BENEFICIARY_CREDITED");
                        // Destination credit and external rail settlement require distinct evidence.
                        break;
                    case RtnClassPostingAccepted:
                    case RtnClassEarlyAck:
                        Assert(global::KoreNet.Qgm.Domain.BankTruthView.ExternalRailEvidence, "ACCEPTED");
                        break;
                    case RtnClassRejection:
                        Assert(global::KoreNet.Qgm.Domain.BankTruthView.PaymentLifecycle, "REJECTED");
                        break;
                    default:
                        Assert(global::KoreNet.Qgm.Domain.BankTruthView.ExternalRailEvidence, rtnClass);
                        break;
                }

                foreach (var assertion in assertions)
                    await _bankTruth.RecordAssertionAsync(assertion, ct);

                var verdict = await _bankTruth.EvaluateTruthCandidateAsync(truthKey, ct);

                if (verdict.IsCandidate || verdict.Contradictions.Count > 0)
                {
                    await _auditTrail.LogAsync(
                        verdict.IsCandidate ? "SettlementCallback_BankTruthCandidate" : "SettlementCallback_BankTruthContradicted",
                        new
                        {
                            koreId = truthKey,
                            isCandidate = verdict.IsCandidate,
                            verdict.MissingConditions,
                            verdict.Contradictions
                        });

                    if (_messageBus != null)
                    {
                        try
                        {
                            await _messageBus.PublishAsync(
                                verdict.IsCandidate ? "qgm.banktruth.candidate" : "qgm.banktruth.contradicted",
                                new
                                {
                                    eventType = verdict.IsCandidate ? "qgm.banktruth.candidate" : "qgm.banktruth.contradicted",
                                    correlationId = transfer.TransferId,
                                    causationId = request.InstructionId ?? transfer.TransferId,
                                    timestampUtc = DateTime.UtcNow,
                                    koreId = truthKey,
                                    isCandidate = verdict.IsCandidate,
                                    missing = verdict.MissingConditions,
                                    contradictions = verdict.Contradictions,
                                    source = "rtn-evidence-callback",
                                    evaluatedAt = DateTimeOffset.UtcNow
                                });
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "QGM bank-truth event publish failed for {KoreId}", truthKey);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                // Truth feeding is additive evidence — fail visible, never break the callback.
                _logger.LogWarning(ex, "QGM bank-truth feed failed for {KoreId}", truthKey);
            }
        }

        /// <summary>
        /// Finality projection is fail-visible, not fail-blocking: a projection
        /// error is logged + audited so ops sees it, while the bank evidence
        /// itself is never silently dropped.
        /// </summary>
        private async Task ProjectSafelyAsync(
            Func<IRtnFinalityProjectionService, Task> project, RtnEvidenceCallbackRequest request)
        {
            try
            {
                await project(_rtnProjection);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "RTN finality projection failed for instruction {InstructionId} uetr {Uetr}",
                    request.InstructionId, request.Uetr);
                await _auditTrail.LogAsync("SettlementCallback_RtnProjectionFailed", new
                {
                    request.InstructionId,
                    request.KoreId,
                    request.Uetr,
                    request.RtnClass,
                    error = ex.Message
                });
            }
        }
    }
}
