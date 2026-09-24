using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Models;
using Common.Fabric.Services;
using Common.Fabric.SettlementTruth;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;
using Fabric.Data.Entities.PostSettlement;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class FabricVisibilityMetricsDataService : IVisibilityMetricsDataService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<FabricVisibilityMetricsDataService> _logger;

        public FabricVisibilityMetricsDataService(
            FabricDbContext db,
            ILogger<FabricVisibilityMetricsDataService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<EscrowMetrics> GetEscrowMetricsAsync(CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);

            var active = await _db.TreasuryReservations
                .AsNoTracking()
                .Where(r => r.Status == ReservationStatus.Reserved || r.Status == ReservationStatus.Committed)
                .ToListAsync(ct);

            var now = DateTime.UtcNow;
            var expiredReserved = active.Count(r =>
                r.Status == ReservationStatus.Reserved && r.ExpiresAt < now);

            return new EscrowMetrics
            {
                TotalActiveEscrows = active.Count,
                TotalEscrowValue = active.Sum(r => r.Amount),
                EscrowsAwaitingRelease = active.Count(r => r.Status == ReservationStatus.Reserved),
                EscrowsInDispute = expiredReserved,
                AverageEscrowDuration = active.Count == 0
                    ? TimeSpan.Zero
                    : TimeSpan.FromHours(active.Average(r => (now - r.CreatedAt).TotalHours)),
            };
        }

        public async Task<SettlementMetrics> GetSettlementMetricsAsync(CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);

            var today = DateTime.UtcNow.Date;
            var todayTx = await _db.SettlementTransactions
                .AsNoTracking()
                .Where(t => t.CreatedAt >= today)
                .ToListAsync(ct);

            var completed = todayTx.Where(IsSettlementCompleted).ToList();
            var pending = todayTx.Count(IsSettlementPending);

            var successRate = todayTx.Count == 0
                ? 0.0
                : (completed.Count * 100.0) / todayTx.Count;

            var avgSettlementMinutes = completed
                .Where(t => t.SettledAt.HasValue)
                .Select(t => (t.SettledAt!.Value - t.CreatedAt).TotalMinutes)
                .DefaultIfEmpty(0)
                .Average();

            return new SettlementMetrics
            {
                TotalSettlementsToday = todayTx.Count,
                TotalSettlementValueToday = todayTx.Sum(t => t.Amount),
                AverageSettlementTime = TimeSpan.FromMinutes(avgSettlementMinutes),
                SuccessRate = successRate,
                PendingSettlements = pending,
            };
        }

        public async Task<PaymentMetrics> GetPaymentMetricsAsync(CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);

            var today = DateTimeOffset.UtcNow.Date;
            var staged = await _db.StagedTransactions
                .AsNoTracking()
                .Where(t => t.PreparedAt >= today)
                .ToListAsync(ct);

            var completed = staged.Where(t => t.State == StagedTransactionState.Committed).ToList();
            var pending = staged.Count(t => t.State == StagedTransactionState.Prepared);

            var successRate = staged.Count == 0 ? 0.0 : (completed.Count * 100.0) / staged.Count;

            // StagedTransaction has PreparedAt only; committed duration is not persisted separately.
            var avgPaymentMinutes = 0.0;

            return new PaymentMetrics
            {
                TotalPaymentsToday = staged.Count,
                TotalPaymentValueToday = staged.Sum(t => t.Amount),
                AveragePaymentTime = TimeSpan.FromMinutes(avgPaymentMinutes),
                SuccessRate = successRate,
                PendingPayments = pending,
            };
        }

        public async Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default)
        {
            var dbOk = await _db.Database.CanConnectAsync(ct);
            var now = DateTime.UtcNow;
            var oneMinuteAgo = now.AddMinutes(-1);
            var today = now.Date;

            var pendingSettlements = dbOk
                ? await _db.SettlementTransactions.AsNoTracking()
                    .CountAsync(t => t.Status == "PENDING" || t.Status == "PROCESSING", ct)
                : 0;

            var throughput = dbOk
                ? await _db.SettlementTransactions.AsNoTracking()
                    .CountAsync(t => t.CreatedAt >= oneMinuteAgo, ct)
                : 0;

            var todaySettled = dbOk
                ? await _db.SettlementTransactions.AsNoTracking()
                    .Where(t => t.CreatedAt >= today && t.SettledAt.HasValue)
                    .Select(t => (double?)(t.SettledAt!.Value - t.CreatedAt).TotalMilliseconds)
                    .ToListAsync(ct)
                : new List<double?>();

            var avgLatency = todaySettled.Count == 0
                ? 0
                : todaySettled.Where(x => x.HasValue).Select(x => x!.Value).DefaultIfEmpty(0).Average();

            var overall = dbOk && pendingSettlements < 1000 ? "HEALTHY" : dbOk ? "DEGRADED" : "UNHEALTHY";

            return new SystemHealthData
            {
                OverallHealth = overall,
                ComponentHealth = new Dictionary<string, ComponentHealth>
                {
                    ["database"] = new ComponentHealth
                    {
                        Status = dbOk ? "UP" : "DOWN",
                        Uptime = dbOk ? 100 : 0,
                        LastChecked = now,
                    },
                    ["visibility-metrics-api"] = new ComponentHealth
                    {
                        Status = "UP",
                        Uptime = 100,
                        LastChecked = now,
                    },
                    ["settlement-pipeline"] = new ComponentHealth
                    {
                        Status = pendingSettlements == 0 ? "UP" : "DEGRADED",
                        Uptime = pendingSettlements == 0 ? 100 : Math.Max(0, 100 - Math.Min(pendingSettlements, 100)),
                        LastChecked = now,
                    },
                },
                ActiveConnections = pendingSettlements,
                ThroughputPerSecond = throughput,
                AverageLatencyMs = avgLatency,
                LastUpdated = now,
            };
        }

        public async Task<List<AlertData>> GetActiveAlertsAsync(
            global::Common.Fabric.Services.AlertSeverity? severity = null,
            CancellationToken ct = default)
        {
            var alerts = new List<AlertData>();
            var now = DateTime.UtcNow;

            if (!await _db.Database.CanConnectAsync(ct))
            {
                alerts.Add(new AlertData
                {
                    AlertId = $"ALT-DB-{now:yyyyMMddHHmmss}",
                    Severity = global::Common.Fabric.Services.AlertSeverity.Critical,
                    Title = "Database connectivity",
                    Message = "Fabric database is unreachable from visibility metrics API",
                    Component = "FabricDbContext",
                    CreatedAt = now,
                    IsResolved = false,
                });
            }
            else
            {
                var pendingSettlements = await _db.SettlementTransactions.AsNoTracking()
                    .CountAsync(t => t.Status == "PENDING" || t.Status == "PROCESSING", ct);
                if (pendingSettlements > 0)
                {
                    alerts.Add(new AlertData
                    {
                        AlertId = $"ALT-SETTLE-PENDING-{pendingSettlements}",
                        Severity = global::Common.Fabric.Services.AlertSeverity.Warning,
                        Title = "Pending settlements",
                        Message = $"{pendingSettlements} settlement(s) awaiting completion",
                        Component = "Settlement",
                        CreatedAt = now,
                        IsResolved = false,
                    });
                }

                var activeRestrictions = await _db.RegulatoryRestrictions.AsNoTracking()
                    .CountAsync(r => r.IsActive, ct);
                if (activeRestrictions > 0)
                {
                    alerts.Add(new AlertData
                    {
                        AlertId = $"ALT-REG-ACTIVE-{activeRestrictions}",
                        Severity = global::Common.Fabric.Services.AlertSeverity.Warning,
                        Title = "Active regulatory restrictions",
                        Message = $"{activeRestrictions} active regulatory restriction(s)",
                        Component = "Compliance",
                        CreatedAt = now,
                        IsResolved = false,
                    });
                }

                var expiredReservations = await _db.TreasuryReservations.AsNoTracking()
                    .CountAsync(
                        r => r.Status == ReservationStatus.Reserved && r.ExpiresAt < now,
                        ct);
                if (expiredReservations > 0)
                {
                    alerts.Add(new AlertData
                    {
                        AlertId = $"ALT-ESCROW-EXPIRED-{expiredReservations}",
                        Severity = global::Common.Fabric.Services.AlertSeverity.Critical,
                        Title = "Expired treasury reservations",
                        Message = $"{expiredReservations} reservation(s) past expiry still RESERVED",
                        Component = "Treasury",
                        CreatedAt = now,
                        IsResolved = false,
                    });
                }
            }

            if (severity.HasValue)
            {
                alerts = alerts.Where(a => a.Severity == severity.Value).ToList();
            }

            return alerts;
        }

        public async Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);

            var reservation = await _db.TreasuryReservations.AsNoTracking()
                .FirstOrDefaultAsync(r => r.ReservationId == escrowId, ct)
                ?? throw new KeyNotFoundException($"escrow not found: {escrowId}");

            var timeline = BuildEscrowTimeline(reservation);
            var agent = reservation.InitiatedBy;
            if (string.IsNullOrWhiteSpace(agent))
            {
                agent = reservation.VaultId;
            }

            return new EscrowVisibilityData
            {
                EscrowId = reservation.ReservationId,
                State = reservation.Status,
                Amount = reservation.Amount,
                Currency = reservation.Currency,
                Depositor = reservation.VaultId,
                Beneficiary = reservation.Reference ?? reservation.Purpose,
                Agent = agent,
                CreatedAt = reservation.CreatedAt,
                ReleaseConditions = new List<VisibilityEscrowCondition>
                {
                    new()
                    {
                        ConditionId = "RESERVATION_COMMIT",
                        Description = "Treasury reservation must reach COMMITTED before release",
                        Status = reservation.Status == ReservationStatus.Committed ? "MET" : "PENDING",
                    },
                    new()
                    {
                        ConditionId = "RESERVATION_NOT_EXPIRED",
                        Description = "Reservation must not be past ExpiresAt while RESERVED",
                        Status = reservation.Status == ReservationStatus.Reserved && reservation.ExpiresAt < DateTime.UtcNow
                            ? "FAILED"
                            : "MET",
                    },
                },
                Timeline = timeline,
                ComplianceStatus = reservation.Status switch
                {
                    ReservationStatus.Expired => "EXPIRED",
                    ReservationStatus.Released => "RELEASED",
                    _ => "CLEAR",
                },
                BlockchainAnchors = string.IsNullOrWhiteSpace(reservation.RequestHash)
                    ? new List<string>()
                    : new List<string> { reservation.RequestHash },
            };
        }

        public async Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);

            var tx = await ResolveSettlementAsync(settlementId, ct)
                ?? throw new KeyNotFoundException($"settlement not found: {settlementId}");

            var phases = BuildSettlementPhases(tx);
            var currentPhase = phases.LastOrDefault(p =>
                    p.Status is "IN_PROGRESS" or "COMPLETED")?.Phase
                ?? tx.Status;

            DateTime? estimated = tx.SettledAt;
            if (!estimated.HasValue && tx.CreatedAt != default)
            {
                var avgMinutes = await _db.SettlementTransactions.AsNoTracking()
                    .Where(t => t.SettledAt.HasValue && t.CreatedAt >= DateTime.UtcNow.Date)
                    .Select(t => (t.SettledAt!.Value - t.CreatedAt).TotalMinutes)
                    .DefaultIfEmpty(0)
                    .AverageAsync(ct);
                if (avgMinutes > 0)
                {
                    estimated = tx.CreatedAt.AddMinutes(avgMinutes);
                }
            }

            return new SettlementTrackingData
            {
                SettlementId = tx.Id.ToString(),
                Status = tx.Status,
                CurrentPhase = currentPhase,
                Phases = phases,
                Amount = tx.Amount,
                Currency = tx.Currency,
                SourceAccount = tx.AccountNumber ?? tx.VaultId ?? string.Empty,
                DestinationAccount = tx.GlAccount ?? tx.CustomerId ?? string.Empty,
                TransactionHash = tx.Uetr ?? tx.PaymentId,
                ULLBroadcastTargets = new Dictionary<string, string>
                {
                    ["paymentId"] = tx.PaymentId,
                    ["vaultId"] = tx.VaultId ?? string.Empty,
                    ["settlementReference"] = tx.SettlementReference ?? string.Empty,
                },
                StartedAt = tx.CreatedAt,
                EstimatedCompletionAt = estimated,
            };
        }

        public async Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);

            var steps = new List<TransactionFlowStep>();
            DateTime? startedAt = null;
            DateTime? completedAt = null;
            var currentStatus = "UNKNOWN";
            var apoState = "PENDING";

            var crossing = await ResolvePasaCrossingAsync(transactionId, ct);
            if (crossing != null)
            {
                startedAt = crossing.CreatedAt;
                completedAt = crossing.CompletedAt ?? crossing.NodeDeskCrossedAt;
                steps.Add(new TransactionFlowStep
                {
                    Step = "PASA_RAIL_CROSSING",
                    Component = "PasaRail",
                    Timestamp = crossing.CreatedAt,
                    Status = MapPasaRailStatus(crossing.Status) == "CROSSED" ? "COMPLETED" : "IN_PROGRESS",
                });
            }

            var settlement = await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(
                    t => t.PaymentId == transactionId
                        || t.Uetr == transactionId
                        || t.SettlementReference == transactionId,
                    ct);

            if (settlement != null)
            {
                startedAt ??= settlement.CreatedAt;
                completedAt = settlement.SettledAt ?? settlement.PostedAt;
                currentStatus = settlement.Status;
                apoState = MapApoState(settlement.Status, settlement.GlPosted);

                steps.Add(new TransactionFlowStep
                {
                    Step = "SETTLEMENT_CREATED",
                    Component = "KoreSettlement",
                    Timestamp = settlement.CreatedAt,
                    Status = "COMPLETED",
                });

                if (settlement.SettledAt.HasValue)
                {
                    steps.Add(new TransactionFlowStep
                    {
                        Step = "SETTLEMENT_SETTLED",
                        Component = "KoreSettlement",
                        Timestamp = settlement.SettledAt,
                        Status = "COMPLETED",
                    });
                }

                if (settlement.GlPosted)
                {
                    steps.Add(new TransactionFlowStep
                    {
                        Step = "GL_POSTED",
                        Component = "CoreLedger",
                        Timestamp = settlement.PostedAt ?? settlement.SettledAt,
                        Status = "COMPLETED",
                    });
                }

                if (Guid.TryParse(settlement.PaymentId, out var paymentGuid))
                {
                    var posting = await _db.PostingVisibilities.AsNoTracking()
                        .FirstOrDefaultAsync(p => p.PaymentId == paymentGuid, ct);
                    if (posting != null)
                    {
                        steps.Add(new TransactionFlowStep
                        {
                            Step = "POSTING_VISIBILITY",
                            Component = "PostSettlement",
                            Timestamp = posting.LastCheckedAt,
                            Status = posting.IsCustomerVisible ? "COMPLETED" : "IN_PROGRESS",
                        });
                    }
                }
            }

            if (Guid.TryParse(transactionId, out var stagedId))
            {
                var staged = await _db.StagedTransactions.AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Id == stagedId, ct);
                if (staged != null)
                {
                    startedAt ??= staged.PreparedAt.UtcDateTime;
                    currentStatus = staged.State.ToString();
                    apoState = staged.State == StagedTransactionState.Committed ? "SPENDABLE" : "HELD";
                    steps.Insert(0, new TransactionFlowStep
                    {
                        Step = "STAGED_PREPARED",
                        Component = "Treasury.StagedTransaction",
                        Timestamp = staged.PreparedAt.UtcDateTime,
                        Status = staged.State == StagedTransactionState.Prepared ? "IN_PROGRESS" : "COMPLETED",
                    });
                }
            }

            var reservation = await _db.TreasuryReservations.AsNoTracking()
                .FirstOrDefaultAsync(
                    r => r.ReservationId == transactionId
                        || r.IdempotencyKey == transactionId
                        || r.CorrelationId == transactionId,
                    ct);

            if (reservation != null)
            {
                startedAt ??= reservation.CreatedAt;
                steps.Insert(0, new TransactionFlowStep
                {
                    Step = "TREASURY_RESERVED",
                    Component = "TreasuryReservation",
                    Timestamp = reservation.CreatedAt,
                    Status = reservation.Status == ReservationStatus.Reserved ? "IN_PROGRESS" : "COMPLETED",
                });
            }

            if (steps.Count == 0)
            {
                throw new KeyNotFoundException($"transaction not found: {transactionId}");
            }

            var totalDuration = startedAt.HasValue && completedAt.HasValue
                ? completedAt.Value - startedAt.Value
                : TimeSpan.Zero;

            return new TransactionFlowData
            {
                TransactionId = transactionId,
                FlowSteps = steps,
                TotalDuration = totalDuration,
                CurrentStatus = currentStatus,
                CurrentApoState = apoState,
            };
        }

        public async Task<string> GetPasaRailStatusAsync(string transactionId, CancellationToken ct = default)
        {
            var crossing = await ResolvePasaCrossingAsync(transactionId, ct);
            if (crossing == null)
            {
                _logger.LogWarning("PASA crossing not found for {TransactionId}", transactionId);
                return "NOT_FOUND";
            }

            return MapPasaRailStatus(crossing.Status);
        }

        public async Task<bool> ValidateNodeDeskAsync(string transactionId, CancellationToken ct = default)
        {
            var crossing = await ResolvePasaCrossingAsync(transactionId, ct);
            if (crossing == null || !crossing.NodeDeskCrossedAt.HasValue)
            {
                return false;
            }

            var status = (PasaRailCrossingStatusEnum)crossing.Status;
            if (status is PasaRailCrossingStatusEnum.FAILED or PasaRailCrossingStatusEnum.REJECTED)
            {
                return false;
            }

            if (Guid.TryParse(transactionId, out var paymentId))
            {
                var posting = await _db.PostingVisibilities.AsNoTracking()
                    .FirstOrDefaultAsync(p => p.PaymentId == paymentId, ct);
                if (posting != null)
                {
                    return posting.IsCustomerVisible && posting.AvailableBalanceIndicated;
                }
            }

            return crossing.NodeDeskCrossedAt.HasValue
                && status >= PasaRailCrossingStatusEnum.NODE_DESK_CROSSED;
        }

        public async Task<ComplianceVisibilityData> GetComplianceVisibilitySummaryAsync(CancellationToken ct = default)
        {
            await EnsureDatabaseAsync(ct);
            var now = DateTime.UtcNow;

            var activeRestrictions = await _db.RegulatoryRestrictions.AsNoTracking()
                .Where(r => r.IsActive)
                .ToListAsync(ct);

            var totalUsers = await _db.ProductionUsers.AsNoTracking().CountAsync(ct);
            var complianceVerified = totalUsers == 0
                ? 0
                : await _db.ProductionUsers.AsNoTracking().CountAsync(u => u.ComplianceVerified, ct);

            var checks = new List<global::Common.Fabric.Models.ComplianceCheck>
            {
                BuildComplianceCheck(
                    "OFAC_SDN",
                    "Production user compliance verification",
                    totalUsers == 0 ? "NO_DATA" : complianceVerified == totalUsers ? "CLEAR" : "REVIEW",
                    totalUsers == 0 ? 0 : (complianceVerified * 100.0) / totalUsers,
                    now),
                BuildComplianceCheck(
                    "REGULATORY_RESTRICTIONS",
                    "Active regulatory restrictions",
                    activeRestrictions.Count == 0 ? "CLEAR" : "ACTIVE",
                    activeRestrictions.Count == 0 ? 100 : Math.Max(0, 100 - activeRestrictions.Count),
                    now),
                BuildComplianceCheck(
                    "SETTLEMENT_CONTROLS",
                    "Settlement pipeline controls",
                    await _db.SettlementTransactions.AsNoTracking()
                        .AnyAsync(t => t.Status == "FAILED", ct)
                        ? "REVIEW"
                        : "COMPLIANT",
                    await ComputeSettlementComplianceScoreAsync(ct),
                    now),
            };

            var violations = activeRestrictions
                .Take(20)
                .Select(r =>
                    $"{r.RestrictionType}:{r.EntityName ?? r.EntityId ?? "unknown"} [byte 0x9d] {r.Reason ?? "active"}")
                .ToList();

            var jurisdictions = activeRestrictions
                .Select(r => r.SanctionsProgram)
                .Where(s => !string.IsNullOrWhiteSpace(s))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToList();

            if (jurisdictions.Count == 0)
            {
                jurisdictions.Add("ZA");
            }

            var overallScore = checks.Count == 0 ? 0 : checks.Average(c => c.Score);

            return new ComplianceVisibilityData
            {
                OverallComplianceScore = Math.Round(overallScore, 2),
                CertificationStatus = activeRestrictions.Count == 0 ? "ACTIVE" : "RESTRICTED",
                NextAuditDate = now.AddDays(90),
                RegulatoryJurisdictions = jurisdictions,
                RecentViolations = violations,
                ComplianceChecks = checks,
            };
        }

        private async Task EnsureDatabaseAsync(CancellationToken ct)
        {
            if (!await _db.Database.CanConnectAsync(ct))
            {
                throw new InvalidOperationException("database unavailable");
            }
        }

        private async Task<SettlementTransactionEntity?> ResolveSettlementAsync(string settlementId, CancellationToken ct)
        {
            if (Guid.TryParse(settlementId, out var guid))
            {
                var byId = await _db.SettlementTransactions.AsNoTracking()
                    .FirstOrDefaultAsync(t => t.Id == guid, ct);
                if (byId != null)
                {
                    return byId;
                }
            }

            return await _db.SettlementTransactions.AsNoTracking()
                .FirstOrDefaultAsync(
                    t => t.PaymentId == settlementId
                        || t.SettlementReference == settlementId
                        || t.Uetr == settlementId,
                    ct);
        }

        private async Task<PasaRailCrossingStateEntity?> ResolvePasaCrossingAsync(string transactionId, CancellationToken ct)
        {
            return await _db.PasaRailCrossingStates.AsNoTracking()
                .FirstOrDefaultAsync(
                    c => c.KoreId == transactionId
                        || c.Uetr == transactionId
                        || c.CrossingId == transactionId,
                    ct);
        }

        private static global::Common.Fabric.Models.ComplianceCheck BuildComplianceCheck(
            string checkType,
            string checkName,
            string status,
            double score,
            DateTime now) =>
            new()
            {
                CheckType = checkType,
                CheckName = checkName,
                Status = status,
                Passed = score >= 95,
                IsCompliant = score >= 95,
                Score = score,
                LastChecked = now,
                ValidatedAt = now,
            };

        private async Task<double> ComputeSettlementComplianceScoreAsync(CancellationToken ct)
        {
            var today = DateTime.UtcNow.Date;
            var todayCount = await _db.SettlementTransactions.AsNoTracking()
                .CountAsync(t => t.CreatedAt >= today, ct);
            if (todayCount == 0)
            {
                return 100;
            }

            var failed = await _db.SettlementTransactions.AsNoTracking()
                .CountAsync(t => t.CreatedAt >= today && t.Status == "FAILED", ct);
            return Math.Max(0, 100 - ((failed * 100.0) / todayCount));
        }

        private static List<EscrowEvent> BuildEscrowTimeline(TreasuryReservation reservation)
        {
            var timeline = new List<EscrowEvent>
            {
                new()
                {
                    Timestamp = reservation.CreatedAt,
                    Event = "RESERVED",
                    Actor = reservation.InitiatedBy ?? reservation.VaultId,
                },
            };

            if (reservation.CommittedAt.HasValue)
            {
                timeline.Add(new EscrowEvent
                {
                    Timestamp = reservation.CommittedAt.Value,
                    Event = "COMMITTED",
                    Actor = reservation.VaultId,
                });
            }

            if (reservation.ReleasedAt.HasValue)
            {
                timeline.Add(new EscrowEvent
                {
                    Timestamp = reservation.ReleasedAt.Value,
                    Event = "RELEASED",
                    Actor = reservation.VaultId,
                });
            }

            return timeline;
        }

        private static List<SettlementPhase> BuildSettlementPhases(SettlementTransactionEntity tx)
        {
            var phases = new List<SettlementPhase>
            {
                new()
                {
                    Phase = "INITIATED",
                    Status = "COMPLETED",
                    StartedAt = tx.CreatedAt,
                    CompletedAt = tx.CreatedAt,
                },
            };

            var isSettled = IsSettlementCompleted(tx);

            phases.Add(new SettlementPhase
            {
                Phase = "SETTLEMENT",
                Status = isSettled ? "COMPLETED" : "IN_PROGRESS",
                StartedAt = tx.CreatedAt,
                CompletedAt = tx.SettledAt,
            });

            phases.Add(new SettlementPhase
            {
                Phase = "GL_POST",
                Status = tx.GlPosted ? "COMPLETED" : isSettled ? "IN_PROGRESS" : "PENDING",
                StartedAt = tx.SettledAt,
                CompletedAt = tx.PostedAt,
            });

            return phases;
        }

        private static bool IsSettlementCompleted(SettlementTransactionEntity t) =>
            string.Equals(t.Status, "SETTLED", StringComparison.OrdinalIgnoreCase)
            || string.Equals(t.Status, "COMPLETED", StringComparison.OrdinalIgnoreCase)
            || t.SettledAt.HasValue;

        private static bool IsSettlementPending(SettlementTransactionEntity t) =>
            string.Equals(t.Status, "PENDING", StringComparison.OrdinalIgnoreCase)
            || string.Equals(t.Status, "PROCESSING", StringComparison.OrdinalIgnoreCase);

        private static string MapPasaRailStatus(int status)
        {
            var enumStatus = (PasaRailCrossingStatusEnum)status;
            return enumStatus switch
            {
                PasaRailCrossingStatusEnum.COMPLETED => "CROSSED",
                PasaRailCrossingStatusEnum.NODE_DESK_CROSSED => "CROSSED",
                PasaRailCrossingStatusEnum.FAILED => "FAILED",
                PasaRailCrossingStatusEnum.REJECTED => "FAILED",
                _ => "PENDING",
            };
        }

        private static string MapApoState(string status, bool glPosted)
        {
            if (glPosted)
            {
                return "SPENDABLE";
            }

            if (string.Equals(status, "SETTLED", StringComparison.OrdinalIgnoreCase)
                || string.Equals(status, "COMPLETED", StringComparison.OrdinalIgnoreCase))
            {
                return "AVAILABLE";
            }

            if (string.Equals(status, "PENDING", StringComparison.OrdinalIgnoreCase)
                || string.Equals(status, "PROCESSING", StringComparison.OrdinalIgnoreCase))
            {
                return "DEPENDABLE";
            }

            return "HELD";
        }
    }
}
