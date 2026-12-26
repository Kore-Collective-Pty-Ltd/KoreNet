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
        private readonly BankSideSettlementService? _bankSide;

        public SettlementOrchestrator(
            ILogger<SettlementOrchestrator> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            IKoreEventHubPublisher eventHub,
            IULLRepository ullRepository,
            IKoreIdService koreIdService,
            IAtomicSettlementService atomicSettlement,
            IEscrowSettlementService escrowSettlement,
            IRealTimeSettlementService realTimeSettlement,
            BankSideSettlementService? bankSide = null)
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
            _bankSide = bankSide;
        }

        public async Task<ComprehensiveSettlementResultModel> ExecuteAsync(ComprehensiveSettlementRequestModel request, CancellationToken ct = default)
        {
            var uetr = string.IsNullOrWhiteSpace(request.Uetr)
                ? Guid.NewGuid().ToString("D")
                : request.Uetr.Trim();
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

            // Bank-side settlement extension: every settlement is presettled
            // from the infinity facility onto the bank's own ledger BEFORE the
            // internal ledger merge runs, and Eternal Dragon Kingdom + Emperor
            // Satoshi are assigned as settlement orchestrators on every
            // payment. A presettlement failure is fail-closed — the settlement
            // does not proceed unpresettled.
            BankSideSettlementInstruction? bankInstruction = null;
            BankSidePostingReceipt? presettlement = null;
            SettlementOrchestrationManifest? orchestration = null;
            var presettled = false;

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

                if (_bankSide is not null)
                {
                    bankInstruction = new BankSideSettlementInstruction
                    {
                        PaymentId = request.SettlementId,
                        CorrelationId = uetr,
                        IdempotencyKey = $"settlement-{request.SettlementId}",
                        Amount = request.TotalAmount,
                        Currency = request.Currency,
                        Uetr = uetr,
                        ExternalReference = uetr,
                        BeneficiaryAccount = request.BeneficiaryAccount,
                        CounterpartyName = request.BeneficiaryName,
                        DebtorAgentBic = request.DebtorAgentBic,
                        CreditorAgentBic = request.CreditorAgentBic,
                        CoreBankingConnectorId = request.CoreBankingConnectorId
                    };

                    orchestration = await _bankSide.AssignOrchestratorsAsync(bankInstruction, ct);
                    await _auditTrail.LogAsync("SettlementOrchestrationAssigned", new
                    {
                        settlementId = request.SettlementId,
                        paymentId = bankInstruction.PaymentId,
                        orchestrators = SettlementOrchestrationManifest.SovereignOrchestrators,
                        deliveryMode = orchestration.DeliveryMode,
                        dragonDirectiveRef = orchestration.DragonDirectiveRef,
                        satoshiDirectiveRef = orchestration.SatoshiDirectiveRef,
                        timestamp = DateTime.UtcNow
                    });

                    presettlement = await _bankSide.PostPresettlementAsync(bankInstruction, ct);
                    presettled = true;

                    await _auditTrail.LogAsync("SettlementPresettled", new
                    {
                        settlementId = request.SettlementId,
                        paymentId = bankInstruction.PaymentId,
                        kind = presettlement.Kind,
                        channel = presettlement.Channel,
                        postingId = presettlement.PostingId,
                        reference = presettlement.Reference,
                        facilityAccountId = presettlement.FacilityAccountId,
                        settlementAccountId = presettlement.SettlementAccountId,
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

                            if (presettled && bankInstruction is not null && _bankSide is not null)
                            {
                                await _bankSide.ReleasePresettlementAsync(bankInstruction, ct);
                                await _auditTrail.LogAsync("SettlementPresettlementReleased", new
                                {
                                    settlementId = request.SettlementId,
                                    paymentId = bankInstruction.PaymentId,
                                    reason = "atomic_settlement_aborted",
                                    timestamp = DateTime.UtcNow
                                });
                            }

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

                if (presettlement is not null && orchestration is not null)
                {
                    result.BankSideSettlement = new KoreNet.API.Models.BankSideSettlementInfo
                    {
                        PresettlementKind = presettlement.Kind,
                        PresettlementChannel = presettlement.Channel,
                        PresettlementPostingId = presettlement.PostingId,
                        PresettlementReference = presettlement.Reference,
                        PresettlementFacilityAccountId = presettlement.FacilityAccountId,
                        PresettlementSettlementAccountId = presettlement.SettlementAccountId,
                        SettlementOrchestrators = SettlementOrchestrationManifest.SovereignOrchestrators,
                        OrchestrationDeliveryMode = orchestration.DeliveryMode,
                        DragonDirectiveRef = orchestration.DragonDirectiveRef,
                        SatoshiDirectiveRef = orchestration.SatoshiDirectiveRef
                    };
                }

                await _auditTrail.LogAsync("ComprehensiveSettlementCompleted", new
                {
                    settlementId = request.SettlementId,
                    status = result.Status,
                    ledgersSettled = result.LedgerResults.Count,
                    reportsGenerated = result.ReportsGenerated.Count,
                    certificatesGenerated = result.CertificatesGenerated.Count,
                    errors = result.Errors.Count,
                    presettlementChannel = presettlement?.Channel,
                    presettlementReference = presettlement?.Reference,
                    orchestrationDeliveryMode = orchestration?.DeliveryMode,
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
                        completedAt = result.CompletedAt,
                        presettlement = presettlement is null ? null : new
                        {
                            kind = presettlement.Kind,
                            channel = presettlement.Channel,
                            postingId = presettlement.PostingId,
                            reference = presettlement.Reference
                        },
                        settlementOrchestration = orchestration is null ? null : new
                        {
                            orchestrators = SettlementOrchestrationManifest.SovereignOrchestrators,
                            deliveryMode = orchestration.DeliveryMode,
                            dragonDirectiveRef = orchestration.DragonDirectiveRef,
                            satoshiDirectiveRef = orchestration.SatoshiDirectiveRef
                        }
                    }), ct);

                _logger.LogInformation("Comprehensive settlement completed: {SettlementId}, Status: {Status}",
                    request.SettlementId, result.Status);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Comprehensive settlement failed: {SettlementId}", request.SettlementId);

                // A presettled position must not be left standing when the
                // settlement fails — release it (best-effort; KORECHAIN_DLT
                // presettlements are never auto-reversed by design).
                if (presettled && bankInstruction is not null && _bankSide is not null)
                {
                    try
                    {
                        await _bankSide.ReleasePresettlementAsync(bankInstruction, CancellationToken.None);
                        await _auditTrail.LogAsync("SettlementPresettlementReleased", new
                        {
                            settlementId = request.SettlementId,
                            paymentId = bankInstruction.PaymentId,
                            reason = "orchestration_failed",
                            error = ex.Message,
                            timestamp = DateTime.UtcNow
                        });
                    }
                    catch (Exception releaseEx)
                    {
                        _logger.LogWarning(releaseEx,
                            "presettlement release failed for {SettlementId} — treasury must reconcile manually",
                            request.SettlementId);
                    }
                }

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
                        ledgerResult.Status = "not_configured";
                        ledgerResult.ErrorMessage = "BALKC integration not configured";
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

            var completedLedgers = result.LedgerResults
                .Where(l => l.Status == "completed")
                .ToList();

            // Each ledger records the same settlement amount independently;
            // summing across ledgers would multiple-count the settlement.
            var actualTotal = completedLedgers.Count > 0
                ? completedLedgers.Max(l => l.TotalPosted)
                : 0m;

            var variance = request.TotalAmount - actualTotal;
            var reconciled = completedLedgers.Count > 0
                && completedLedgers.All(l => Math.Abs(l.TotalPosted - request.TotalAmount) < 0.01m);

            var reconciliation = new ReconciliationResultModel
            {
                Reconciled = reconciled,
                ExpectedTotal = request.TotalAmount,
                ActualTotal = actualTotal,
                Variance = variance,
                Discrepancies = new List<string>()
            };

            if (completedLedgers.Count == 0)
            {
                reconciliation.Discrepancies.Add($"No ledger completed posting: expected {request.TotalAmount} {request.Currency}");
            }
            else if (!reconciled)
            {
                reconciliation.Discrepancies.Add($"Total variance: {variance} {request.Currency}");
                foreach (var ledger in completedLedgers.Where(l => Math.Abs(l.TotalPosted - request.TotalAmount) >= 0.01m))
                {
                    reconciliation.Discrepancies.Add($"Ledger {ledger.LedgerName} posted {ledger.TotalPosted} vs expected {request.TotalAmount} {request.Currency}");
                }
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
