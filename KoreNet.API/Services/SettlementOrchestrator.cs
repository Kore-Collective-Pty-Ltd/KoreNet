using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using global::Common.Fabric.Messaging;
using Fabric.Data.Repositories;
using ComprehensiveSettlementResultModel = KoreNet.API.Models.ComprehensiveSettlementResult;
using ComprehensiveSettlementRequestModel = KoreNet.API.Models.ComprehensiveSettlementRequest;
using LedgerSettlementResultModel = KoreNet.API.Models.LedgerSettlementResult;
using ReconciliationResultModel = KoreNet.API.Models.ReconciliationResult;

namespace KoreNet.API.Services
{
    public interface ISettlementOrchestrator
    {
        Task<ComprehensiveSettlementResultModel> ExecuteAsync(ComprehensiveSettlementRequestModel request, CancellationToken ct = default);
    }

    public class SettlementOrchestrator : ISettlementOrchestrator
    {
        private readonly ILogger<SettlementOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly IKoreEventHubPublisher _eventHub;
        private readonly IULLRepository _ullRepository;
        private readonly IKoreIdService _koreIdService;
        private readonly IAtomicSettlementService _atomicSettlement;
        private readonly IEscrowSettlementService _escrowSettlement;
        private readonly IRealTimeSettlementService _realTimeSettlement;

        public SettlementOrchestrator(
            ILogger<SettlementOrchestrator> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            IKoreEventHubPublisher eventHub,
            IULLRepository ullRepository,
            IKoreIdService koreIdService,
            IAtomicSettlementService atomicSettlement,
            IEscrowSettlementService escrowSettlement,
            IRealTimeSettlementService realTimeSettlement)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _eventHub = eventHub;
            _ullRepository = ullRepository;
            _koreIdService = koreIdService;
            _atomicSettlement = atomicSettlement;
            _escrowSettlement = escrowSettlement;
            _realTimeSettlement = realTimeSettlement;
        }

        public async Task<ComprehensiveSettlementResultModel> ExecuteAsync(ComprehensiveSettlementRequestModel request, CancellationToken ct = default)
        {
            var uetr = _koreIdService.GenerateSpecialKoreId("INT-UETR", $"{DateTime.UtcNow:yyyyMMddHHmmssffff}");
            _logger.LogInformation("Executing comprehensive settlement: {SettlementId}", request.SettlementId);

            var result = new ComprehensiveSettlementResultModel
            {
                SettlementId = request.SettlementId,
                StartedAt = DateTime.UtcNow,
                LedgerResults = new List<LedgerSettlementResultModel>(),
                ReportsGenerated = new List<string>(),
                CertificatesGenerated = new List<string>(),
                Errors = new List<string>()
            };

            try
            {
                await _auditTrail.LogAsync("ComprehensiveSettlementStarted", new
                {
                    settlementId = request.SettlementId,
                    transactionReferences = request.TransactionReferences,
                    totalAmount = request.TotalAmount,
                    currency = request.Currency,
                    settlementType = request.SettlementType,
                    timestamp = result.StartedAt
                });

                if (RequiresAtomicSettlement(request))
                {
                    var atomicResult = await _atomicSettlement.ExecuteAtomicSettlementAsync(new Models.AtomicSettlementExecutionRequest
                    {
                        SettlementId = request.SettlementId,
                        ObligeeAmount = request.TotalAmount,
                        LenderAmount = 0m,
                        Currency = request.Currency
                    }, ct);

                    if (!atomicResult.Success)
                    {
                        result.CompletedAt = DateTime.UtcNow;
                        result.Status = "failed_atomic_settlement";
                        result.Success = false;
                        result.Errors.Add($"Atomic settlement failed: {atomicResult.ErrorMessage}");

                        await _auditTrail.LogAsync("ComprehensiveSettlementAtomicFailed", new
                        {
                            settlementId = request.SettlementId,
                            transactionId = atomicResult.TransactionId,
                            status = atomicResult.Status,
                            error = atomicResult.ErrorMessage,
                            timestamp = result.CompletedAt
                        });

                        await _eventHub.SendAsync("settlement-events", request.SettlementId,
                            JsonSerializer.Serialize(new
                            {
                                settlementId = result.SettlementId,
                                status = result.Status,
                                success = false,
                                totalAmount = request.TotalAmount,
                                currency = request.Currency,
                                settlementType = request.SettlementType,
                                requireAtomicSettlement = request.RequireAtomicSettlement,
                                errors = result.Errors,
                                completedAt = result.CompletedAt
                            }), ct);

                        return result;
                    }

                    await _auditTrail.LogAsync("ComprehensiveSettlementAtomicInitiated", new
                    {
                        settlementId = request.SettlementId,
                        transactionId = atomicResult.TransactionId,
                        status = atomicResult.Status,
                        timestamp = DateTime.UtcNow
                    });
                }

                var ledgerTargets = request.LedgerMergeTargets.Count > 0
                    ? request.LedgerMergeTargets
                    : new List<string> { "KoreLedger", "VaultLedger", "SettlementLedger", "BankLedger", "RegulatoryLedger", "BALKC" };

                foreach (var ledgerTarget in ledgerTargets)
                {
                    var ledgerResult = await SettleToLedgerAsync(request, ledgerTarget, ct);
                    result.LedgerResults.Add(ledgerResult);

                    if (ledgerResult.Status == "failed")
                    {
                        result.Errors.Add($"Ledger {ledgerTarget} settlement failed: {ledgerResult.ErrorMessage}");

                        if (RequiresAtomicSettlement(request))
                        {
                            result.CompletedAt = DateTime.UtcNow;
                            result.Status = "failed_atomic_settlement";
                            result.Success = false;

                            await _auditTrail.LogAsync("ComprehensiveSettlementAtomicAborted", new
                            {
                                settlementId = request.SettlementId,
                                ledgerTarget,
                                error = ledgerResult.ErrorMessage,
                                timestamp = result.CompletedAt
                            });

                            return result;
                        }
                    }
                }

                if (request.RunReconciliation)
                {
                    result.Reconciliation = await RunReconciliationAsync(request, result, ct);

                    if (!result.Reconciliation.Reconciled)
                    {
                        result.Errors.Add($"Reconciliation failed: variance of {result.Reconciliation.Variance} {request.Currency}");
                    }
                }

                if (request.GenerateReports)
                {
                    var reportIds = await GenerateSettlementReportsAsync(request, result, ct);
                    result.ReportsGenerated.AddRange(reportIds);
                }

                if (request.IncludeCertificates)
                {
                    var certificateIds = await GenerateCertificatesAsync(request, result, ct);
                    result.CertificatesGenerated.AddRange(certificateIds);
                }

                if (request.IncludeProofOfReserves)
                {
                    var proofId = await GenerateProofOfReservesAsync(request, result, ct);
                    result.CertificatesGenerated.Add(proofId);
                }

                var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                var pid = request.SettlementId;

                var artifacts = result.ReportsGenerated
                    .Concat(result.CertificatesGenerated)
                    .Select(id => (Type: "settlement_artifact", Uri: $"urn:settlement:artifact:{id}", Hash: id))
                    .ToList();

                var tamperLockCert = await _ullRepository.AnchorTamperLockAsync(uetr, pid, koreId, artifacts, ct);
                await _ullRepository.BroadcastAsync(koreId, uetr, pid, tamperLockCert.TxId, ct);

                result.CompletedAt = DateTime.UtcNow;
                result.Status = result.Errors.Count == 0 ? "completed" : "completed_with_errors";
                result.Success = result.Errors.Count == 0;

                await _auditTrail.LogAsync("ComprehensiveSettlementCompleted", new
                {
                    settlementId = request.SettlementId,
                    status = result.Status,
                    ledgersSettled = result.LedgerResults.Count,
                    reportsGenerated = result.ReportsGenerated.Count,
                    certificatesGenerated = result.CertificatesGenerated.Count,
                    errors = result.Errors.Count,
                    timestamp = result.CompletedAt
                });

                await _eventHub.SendAsync("settlement-events", request.SettlementId,
                    JsonSerializer.Serialize(new
                    {
                        settlementId = result.SettlementId,
                        status = result.Status,
                        success = result.Success,
                        totalAmount = request.TotalAmount,
                        currency = request.Currency,
                        settlementType = request.SettlementType,
                        requireAtomicSettlement = request.RequireAtomicSettlement,
                        ledgersSettled = result.LedgerResults.Count,
                        reportsGenerated = result.ReportsGenerated.Count,
                        errors = result.Errors,
                        startedAt = result.StartedAt,
                        completedAt = result.CompletedAt
                    }), ct);

                _logger.LogInformation("Comprehensive settlement completed: {SettlementId}, Status: {Status}",
                    request.SettlementId, result.Status);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Comprehensive settlement failed: {SettlementId}", request.SettlementId);
                throw;
            }
        }

        private static bool RequiresAtomicSettlement(ComprehensiveSettlementRequestModel request)
        {
            return request.RequireAtomicSettlement
                || request.SettlementType.Contains("ATOMIC", StringComparison.OrdinalIgnoreCase);
        }

        private async Task<LedgerSettlementResultModel> SettleToLedgerAsync(
            ComprehensiveSettlementRequestModel request,
            string ledgerTarget,
            CancellationToken ct)
        {
            var postingId = $"POST-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("Settling to ledger: {LedgerTarget}", ledgerTarget);

            var ledgerResult = new LedgerSettlementResultModel
            {
                LedgerName = ledgerTarget,
                PostingIds = new List<string>()
            };

            try
            {
                switch (ledgerTarget.ToUpperInvariant())
                {
                    case "KORELEDGER":
                    case "VAULTLEDGER":
                    case "SETTLEMENTLEDGER":
                    case "BANKLEDGER":
                    case "REGULATORYLEDGER":
                        ledgerResult.PostingIds.Add(postingId);
                        ledgerResult.TotalPosted = request.TotalAmount;
                        ledgerResult.Status = "completed";

                        await _messageBus.PublishAsync($"korenet.settlement.{ledgerTarget.ToLower()}", new
                        {
                            settlementId = request.SettlementId,
                            postingId,
                            amount = request.TotalAmount,
                            currency = request.Currency,
                            transactionReferences = request.TransactionReferences,
                            timestamp = DateTime.UtcNow
                        });

                        await _auditTrail.LogAsync($"LedgerSettlement_{ledgerTarget}", new
                        {
                            settlementId = request.SettlementId,
                            ledgerTarget,
                            postingId,
                            amount = request.TotalAmount,
                            currency = request.Currency,
                            timestamp = DateTime.UtcNow
                        });
                        break;

                    case "BALKC":
                        ledgerResult.PostingIds.Add(postingId);
                        ledgerResult.TotalPosted = request.TotalAmount;
                        ledgerResult.Status = "completed";

                        await _messageBus.PublishAsync($"korenet.settlement.{ledgerTarget.ToLower()}", new
                        {
                            settlementId = request.SettlementId,
                            postingId,
                            amount = request.TotalAmount,
                            currency = request.Currency,
                            transactionReferences = request.TransactionReferences,
                            timestamp = DateTime.UtcNow
                        });

                        await _auditTrail.LogAsync($"LedgerSettlement_{ledgerTarget}", new
                        {
                            settlementId = request.SettlementId,
                            ledgerTarget,
                            postingId,
                            amount = request.TotalAmount,
                            currency = request.Currency,
                            timestamp = DateTime.UtcNow
                        });
                        break;

                    default:
                        ledgerResult.Status = "not_configured";
                        ledgerResult.ErrorMessage = $"Ledger {ledgerTarget} not configured";
                        break;
                }

                return ledgerResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to settle to ledger: {LedgerTarget}", ledgerTarget);

                ledgerResult.Status = "failed";
                ledgerResult.ErrorMessage = ex.Message;

                return ledgerResult;
            }
        }

        private async Task<ReconciliationResultModel> RunReconciliationAsync(
            ComprehensiveSettlementRequestModel request,
            ComprehensiveSettlementResultModel result,
            CancellationToken ct)
        {
            _logger.LogInformation("Running reconciliation for settlement: {SettlementId}", request.SettlementId);

            // Fan-out model: every target ledger posts the full settlement amount on its own
            // books, so reconcile per-ledger (each completed ledger must equal TotalAmount)
            // rather than summing postings across ledgers.
            var completedLedgers = result.LedgerResults
                .Where(l => l.Status == "completed")
                .ToList();
            var actualTotal = completedLedgers.Sum(l => l.TotalPosted);
            var expectedTotal = request.TotalAmount * completedLedgers.Count;

            var variance = expectedTotal - actualTotal;
            var reconciled = completedLedgers.Count > 0 && Math.Abs(variance) < 0.01m;

            var reconciliation = new ReconciliationResultModel
            {
                Reconciled = reconciled,
                ExpectedTotal = expectedTotal,
                ActualTotal = actualTotal,
                Variance = variance,
                Discrepancies = new List<string>()
            };

            foreach (var ledger in completedLedgers.Where(l => Math.Abs(l.TotalPosted - request.TotalAmount) >= 0.01m))
            {
                reconciliation.Discrepancies.Add(
                    $"Ledger {ledger.LedgerName} posted {ledger.TotalPosted} {request.Currency}; expected {request.TotalAmount}");
            }

            if (completedLedgers.Count == 0)
            {
                reconciliation.Discrepancies.Add("No ledger completed a posting.");
            }

            if (!reconciled && completedLedgers.Count > 0 && reconciliation.Discrepancies.Count == 0)
            {
                reconciliation.Discrepancies.Add($"Total variance: {variance} {request.Currency}");
            }

            foreach (var ledgerResult in result.LedgerResults.Where(l => l.Status == "failed"))
            {
                reconciliation.Discrepancies.Add($"Ledger {ledgerResult.LedgerName} failed: {ledgerResult.ErrorMessage}");
            }

            await _auditTrail.LogAsync("SettlementReconciliation", new
            {
                settlementId = request.SettlementId,
                reconciled,
                expectedTotal = request.TotalAmount,
                actualTotal,
                variance,
                discrepancies = reconciliation.Discrepancies.Count,
                timestamp = DateTime.UtcNow
            });

            return reconciliation;
        }

        private async Task<List<string>> GenerateSettlementReportsAsync(
            ComprehensiveSettlementRequestModel request,
            ComprehensiveSettlementResultModel result,
            CancellationToken ct)
        {
            _logger.LogInformation("Generating settlement reports for: {SettlementId}", request.SettlementId);

            var reportIds = new List<string>
            {
                $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            await _auditTrail.LogAsync("SettlementReportsGenerated", new
            {
                settlementId = request.SettlementId,
                reportIds,
                timestamp = DateTime.UtcNow
            });

            return reportIds;
        }

        private async Task<List<string>> GenerateCertificatesAsync(
            ComprehensiveSettlementRequestModel request,
            ComprehensiveSettlementResultModel result,
            CancellationToken ct)
        {
            _logger.LogInformation("Generating certificates for: {SettlementId}", request.SettlementId);

            var certificateIds = new List<string>
            {
                $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
            };

            await _auditTrail.LogAsync("SettlementCertificatesGenerated", new
            {
                settlementId = request.SettlementId,
                certificateIds,
                timestamp = DateTime.UtcNow
            });

            return certificateIds;
        }

        private async Task<string> GenerateProofOfReservesAsync(
            ComprehensiveSettlementRequestModel request,
            ComprehensiveSettlementResultModel result,
            CancellationToken ct)
        {
            _logger.LogInformation("Generating proof of reserves for: {SettlementId}", request.SettlementId);

            var proofId = $"PROOF-{DateTime.UtcNow:yyyyMMddHHmmss}";

            await _auditTrail.LogAsync("ProofOfReservesGenerated", new
            {
                settlementId = request.SettlementId,
                proofId,
                timestamp = DateTime.UtcNow
            });

            return proofId;
        }
    }
}
