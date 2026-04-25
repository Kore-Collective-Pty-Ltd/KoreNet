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
using Common.Fabric.DLT;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// Node Desk Verification Service
    /// 
    /// CRITICAL: This service enforces that NO transaction can be marked as:
    /// - CREDITED
    /// - POSTED
    /// - VISIBLE
    /// - DEPENDABLE
    /// - AVAILABLE
    /// - SPENDABLE
    /// 
    /// UNTIL the PASA Rails have ACTUALLY crossed the Node Desk.
    /// 
    /// PROBLEM BEING SOLVED:
    /// ====================
    /// "All the people say funds is there and all credit and posted, 
    ///  when the PASA Rails haven't cross the node desk"
    /// 
    /// This means the system was showing false positives - marking transactions
    /// as credited/posted based on internal state changes, NOT based on actual
    /// PASA rail confirmation from the node desk.
    /// 
    /// NODE DESK VERIFICATION FLOW:
    /// ============================
    /// 
    /// 1. TRANSACTION_INITIATED
    ///    - Internal state only
    ///    - NO credit/posted status allowed
    ///    - NodeDeskStatus: NOT_SUBMITTED
    /// 
    /// 2. PASA_RAIL_SUBMITTED
    ///    - Submitted to PASA rail (SAMOS/EFT/RTC/PayShap)
    ///    - NO credit/posted status allowed
    ///    - NodeDeskStatus: SUBMITTED_PENDING
    /// 
    /// 3. NODE_DESK_RECEIVED
    ///    - Node desk has received the transaction
    ///    - NO credit/posted status allowed yet
    ///    - NodeDeskStatus: RECEIVED_PENDING_VERIFICATION
    /// 
    /// 4. NODE_DESK_VERIFIED
    ///    - Node desk has VERIFIED the transaction
    ///    - PASA rail crossing CONFIRMED
    ///    - NOW credit status can be set
    ///    - NodeDeskStatus: VERIFIED
    /// 
    /// 5. NODE_DESK_SETTLED
    ///    - Settlement CONFIRMED by node desk
    ///    - NOW posted status can be set
    ///    - NodeDeskStatus: SETTLED
    /// 
    /// 6. NODE_DESK_FINAL
    ///    - Final confirmation from node desk
    ///    - NOW visibility states can progress
    ///    - NodeDeskStatus: FINAL
    /// 
    /// ENFORCEMENT RULES:
    /// ==================
    /// - CREDITED requires NodeDeskStatus >= VERIFIED
    /// - POSTED requires NodeDeskStatus >= SETTLED
    /// - VISIBLE requires NodeDeskStatus >= FINAL
    /// - DEPENDABLE requires NodeDeskStatus == FINAL + 1 hour elapsed
    /// - AVAILABLE requires NodeDeskStatus == FINAL + confirmation from beneficiary bank
    /// - SPENDABLE requires NodeDeskStatus == FINAL + beneficiary bank posting confirmed
    /// 
    /// Any attempt to set these statuses WITHOUT proper node desk verification
    /// will be REJECTED and logged as a compliance violation.
    /// </summary>
    public interface INodeDeskVerificationService
    {
        /// <summary>
        /// Submit transaction to PASA rail and track node desk status
        /// </summary>
        Task<NodeDeskSubmissionResult> SubmitToNodeDeskAsync(
            NodeDeskSubmissionRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Verify if a transaction can be marked as credited
        /// REQUIRES: NodeDeskStatus >= VERIFIED
        /// </summary>
        Task<NodeDeskVerificationResult> CanMarkAsCreditedAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify if a transaction can be marked as posted
        /// REQUIRES: NodeDeskStatus >= SETTLED
        /// </summary>
        Task<NodeDeskVerificationResult> CanMarkAsPostedAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Verify if a transaction can progress to visibility states
        /// REQUIRES: NodeDeskStatus >= FINAL
        /// </summary>
        Task<NodeDeskVerificationResult> CanProgressVisibilityAsync(
            string koreId,
            VisibilityState targetState,
            CancellationToken ct = default);

        /// <summary>
        /// Get current node desk status for a transaction
        /// </summary>
        Task<NodeDeskStatusResult> GetNodeDeskStatusAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Update node desk status (called by PASA rail callbacks)
        /// </summary>
        Task<NodeDeskUpdateResult> UpdateNodeDeskStatusAsync(
            string koreId,
            NodeDeskStatus newStatus,
            string railReference,
            string? verificationCode = null,
            CancellationToken ct = default);

        /// <summary>
        /// Get full node desk trace for a transaction
        /// </summary>
        Task<NodeDeskTrace> GetNodeDeskTraceAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Submit a SWIFT gpi international transaction to node desk.
        /// Uses SWIFT gpi tracker (UETR-based) confirmation instead of PASA rail crossing.
        /// </summary>
        Task<NodeDeskSubmissionResult> SubmitSwiftGpiToNodeDeskAsync(
            SwiftGpiSubmissionRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Update SWIFT gpi tracker status for a transaction.
        /// Maps gpi statuses (ACSP, ACCC, RJCT) to node desk progression.
        /// </summary>
        Task<NodeDeskUpdateResult> UpdateSwiftGpiStatusAsync(
            string koreId,
            string gpiStatus,
            string? gpiReference = null,
            CancellationToken ct = default);
    }

    public class NodeDeskVerificationService : INodeDeskVerificationService
    {
        private readonly ILogger<NodeDeskVerificationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IConfiguration _configuration;

        // In-memory storage for node desk states
        private static readonly Dictionary<string, NodeDeskState> _nodeDeskStates = new();
        private static readonly object _lock = new();

        public NodeDeskVerificationService(
            ILogger<NodeDeskVerificationService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _configuration = configuration;

            SettlementTruthProductionGuard.EnsurePersistentStoreConfigured(
                _configuration,
                nameof(NodeDeskVerificationService));
        }

        public async Task<NodeDeskSubmissionResult> SubmitToNodeDeskAsync(
            NodeDeskSubmissionRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Submitting transaction {KoreId} to Node Desk via {Rail}",
                request.KoreId, request.Rail);

            var state = new NodeDeskState
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Rail = request.Rail,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceBank = request.SourceBank,
                BeneficiaryBank = request.BeneficiaryBank,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                Status = NodeDeskStatus.SUBMITTED_PENDING,
                CreatedAt = DateTime.UtcNow,
                StatusHistory = new List<NodeDeskStatusChange>
                {
                    new NodeDeskStatusChange
                    {
                        FromStatus = NodeDeskStatus.NOT_SUBMITTED,
                        ToStatus = NodeDeskStatus.SUBMITTED_PENDING,
                        Timestamp = DateTime.UtcNow,
                        Reason = "Initial submission to PASA rail"
                    }
                }
            };

            lock (_lock)
            {
                _nodeDeskStates[request.KoreId] = state;
            }

            // Publish submission event
            await _messageBus.PublishAsync("node-desk-submission", new
            {
                EventType = "NODE_DESK_SUBMITTED",
                state.KoreId,
                state.Uetr,
                Rail = state.Rail.ToString(),
                state.Amount,
                state.Currency,
                state.Status,
                Timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("NodeDeskSubmission", new
            {
                state.KoreId,
                state.Uetr,
                Rail = state.Rail.ToString(),
                state.Amount,
                state.Currency,
                state.Status
            });

            _logger.LogInformation(
                "Transaction {KoreId} submitted to Node Desk: Status {Status}",
                request.KoreId, state.Status);

            return new NodeDeskSubmissionResult
            {
                Success = true,
                KoreId = state.KoreId,
                Status = state.Status,
                Message = $"Transaction submitted to {request.Rail} node desk. " +
                         "CREDITED/POSTED status will NOT be available until node desk verification completes."
            };
        }

        public async Task<NodeDeskVerificationResult> CanMarkAsCreditedAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Checking if {KoreId} can be marked as CREDITED", koreId);

            await _auditTrail.LogAsync("NodeDesk.CreditedCheck", new
            {
                KoreId = koreId,
                CheckType = "CREDITED",
                Timestamp = DateTime.UtcNow
            });

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    _logger.LogWarning(
                        "REJECTED: Cannot mark {KoreId} as CREDITED - no node desk submission found",
                        koreId);

                    return new NodeDeskVerificationResult
                    {
                        KoreId = koreId,
                        IsAllowed = false,
                        CurrentStatus = NodeDeskStatus.NOT_SUBMITTED,
                        RequiredStatus = NodeDeskStatus.VERIFIED,
                        Reason = "REJECTED: Transaction has not been submitted to node desk. " +
                                "PASA Rails must cross the node desk before CREDITED status can be set."
                    };
                }

                // CREDITED requires NodeDeskStatus >= VERIFIED
                if (state.Status < NodeDeskStatus.VERIFIED)
                {
                    _logger.LogWarning(
                        "REJECTED: Cannot mark {KoreId} as CREDITED - NodeDeskStatus is {Status}, requires VERIFIED",
                        koreId, state.Status);

                    return new NodeDeskVerificationResult
                    {
                        KoreId = koreId,
                        IsAllowed = false,
                        CurrentStatus = state.Status,
                        RequiredStatus = NodeDeskStatus.VERIFIED,
                        Reason = $"REJECTED: PASA Rails have NOT crossed the node desk. " +
                                $"Current status: {state.Status}. Required: VERIFIED or higher. " +
                                "Cannot mark as CREDITED until node desk verification completes."
                    };
                }

                _logger.LogInformation(
                    "APPROVED: {KoreId} can be marked as CREDITED - NodeDeskStatus is {Status}",
                    koreId, state.Status);

                return new NodeDeskVerificationResult
                {
                    KoreId = koreId,
                    IsAllowed = true,
                    CurrentStatus = state.Status,
                    RequiredStatus = NodeDeskStatus.VERIFIED,
                    Reason = "APPROVED: PASA Rails have crossed the node desk and verification is complete."
                };
            }
        }

        public async Task<NodeDeskVerificationResult> CanMarkAsPostedAsync(
            string koreId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Checking if {KoreId} can be marked as POSTED", koreId);

            await _auditTrail.LogAsync("NodeDesk.PostedCheck", new
            {
                KoreId = koreId,
                CheckType = "POSTED",
                Timestamp = DateTime.UtcNow
            });

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    _logger.LogWarning(
                        "REJECTED: Cannot mark {KoreId} as POSTED - no node desk submission found",
                        koreId);

                    return new NodeDeskVerificationResult
                    {
                        KoreId = koreId,
                        IsAllowed = false,
                        CurrentStatus = NodeDeskStatus.NOT_SUBMITTED,
                        RequiredStatus = NodeDeskStatus.SETTLED,
                        Reason = "REJECTED: Transaction has not been submitted to node desk. " +
                                "PASA Rails must cross the node desk and settle before POSTED status can be set."
                    };
                }

                // POSTED requires NodeDeskStatus >= SETTLED
                if (state.Status < NodeDeskStatus.SETTLED)
                {
                    _logger.LogWarning(
                        "REJECTED: Cannot mark {KoreId} as POSTED - NodeDeskStatus is {Status}, requires SETTLED",
                        koreId, state.Status);

                    return new NodeDeskVerificationResult
                    {
                        KoreId = koreId,
                        IsAllowed = false,
                        CurrentStatus = state.Status,
                        RequiredStatus = NodeDeskStatus.SETTLED,
                        Reason = $"REJECTED: PASA Rails have NOT settled at the node desk. " +
                                $"Current status: {state.Status}. Required: SETTLED or higher. " +
                                "Cannot mark as POSTED until node desk settlement completes."
                    };
                }

                _logger.LogInformation(
                    "APPROVED: {KoreId} can be marked as POSTED - NodeDeskStatus is {Status}",
                    koreId, state.Status);

                return new NodeDeskVerificationResult
                {
                    KoreId = koreId,
                    IsAllowed = true,
                    CurrentStatus = state.Status,
                    RequiredStatus = NodeDeskStatus.SETTLED,
                    Reason = "APPROVED: PASA Rails have crossed the node desk and settlement is complete."
                };
            }
        }

        public async Task<NodeDeskVerificationResult> CanProgressVisibilityAsync(
            string koreId,
            VisibilityState targetState,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Checking if {KoreId} can progress to visibility state {State}",
                koreId, targetState);

            await _auditTrail.LogAsync("NodeDesk.VisibilityCheck", new
            {
                KoreId = koreId,
                TargetState = targetState.ToString(),
                CheckType = "VISIBILITY_PROGRESSION",
                Timestamp = DateTime.UtcNow
            });

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    return new NodeDeskVerificationResult
                    {
                        KoreId = koreId,
                        IsAllowed = false,
                        CurrentStatus = NodeDeskStatus.NOT_SUBMITTED,
                        RequiredStatus = NodeDeskStatus.FINAL,
                        Reason = "REJECTED: Transaction has not been submitted to node desk."
                    };
                }

                // All visibility states require NodeDeskStatus >= FINAL
                if (state.Status < NodeDeskStatus.FINAL)
                {
                    return new NodeDeskVerificationResult
                    {
                        KoreId = koreId,
                        IsAllowed = false,
                        CurrentStatus = state.Status,
                        RequiredStatus = NodeDeskStatus.FINAL,
                        Reason = $"REJECTED: Cannot progress to {targetState}. " +
                                $"Current node desk status: {state.Status}. Required: FINAL. " +
                                "PASA Rails must complete final confirmation at node desk."
                    };
                }

                // Additional checks for specific visibility states
                switch (targetState)
                {
                    case VisibilityState.DEPENDABLE:
                        // Requires FINAL + 1 hour elapsed
                        if (state.FinalConfirmedAt == null ||
                            DateTime.UtcNow - state.FinalConfirmedAt.Value < TimeSpan.FromHours(1))
                        {
                            return new NodeDeskVerificationResult
                            {
                                KoreId = koreId,
                                IsAllowed = false,
                                CurrentStatus = state.Status,
                                RequiredStatus = NodeDeskStatus.FINAL,
                                Reason = "REJECTED: DEPENDABLE requires 1 hour elapsed since FINAL confirmation."
                            };
                        }
                        break;

                    case VisibilityState.AVAILABLE:
                        // Requires beneficiary bank confirmation
                        if (!state.BeneficiaryBankConfirmed)
                        {
                            return new NodeDeskVerificationResult
                            {
                                KoreId = koreId,
                                IsAllowed = false,
                                CurrentStatus = state.Status,
                                RequiredStatus = NodeDeskStatus.FINAL,
                                Reason = "REJECTED: AVAILABLE requires confirmation from beneficiary bank."
                            };
                        }
                        break;

                    case VisibilityState.SPENDABLE:
                        // Requires beneficiary bank posting confirmed
                        if (!state.BeneficiaryBankPosted)
                        {
                            return new NodeDeskVerificationResult
                            {
                                KoreId = koreId,
                                IsAllowed = false,
                                CurrentStatus = state.Status,
                                RequiredStatus = NodeDeskStatus.FINAL,
                                Reason = "REJECTED: SPENDABLE requires beneficiary bank posting confirmation."
                            };
                        }
                        break;
                }

                return new NodeDeskVerificationResult
                {
                    KoreId = koreId,
                    IsAllowed = true,
                    CurrentStatus = state.Status,
                    RequiredStatus = NodeDeskStatus.FINAL,
                    Reason = $"APPROVED: Can progress to {targetState}."
                };
            }
        }

        public async Task<NodeDeskStatusResult> GetNodeDeskStatusAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await _auditTrail.LogAsync("NodeDesk.StatusQuery", new
            {
                KoreId = koreId,
                QueryType = "STATUS",
                Timestamp = DateTime.UtcNow
            });

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    return new NodeDeskStatusResult
                    {
                        KoreId = koreId,
                        Found = false,
                        Status = NodeDeskStatus.NOT_SUBMITTED
                    };
                }

                return new NodeDeskStatusResult
                {
                    KoreId = koreId,
                    Found = true,
                    Status = state.Status,
                    Rail = state.Rail,
                    RailReference = state.RailReference,
                    VerificationCode = state.VerificationCode,
                    SubmittedAt = state.CreatedAt,
                    VerifiedAt = state.VerifiedAt,
                    SettledAt = state.SettledAt,
                    FinalConfirmedAt = state.FinalConfirmedAt,
                    CanBeCredited = state.Status >= NodeDeskStatus.VERIFIED,
                    CanBePosted = state.Status >= NodeDeskStatus.SETTLED,
                    CanProgressVisibility = state.Status >= NodeDeskStatus.FINAL
                };
            }
        }

        public async Task<NodeDeskUpdateResult> UpdateNodeDeskStatusAsync(
            string koreId,
            NodeDeskStatus newStatus,
            string railReference,
            string? verificationCode = null,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Updating node desk status for {KoreId}: {NewStatus}",
                koreId, newStatus);

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    return new NodeDeskUpdateResult
                    {
                        Success = false,
                        ErrorMessage = $"Transaction {koreId} not found in node desk"
                    };
                }

                var previousStatus = state.Status;

                // Validate status progression (can only move forward)
                if (newStatus <= state.Status)
                {
                    return new NodeDeskUpdateResult
                    {
                        Success = false,
                        ErrorMessage = $"Cannot move from {state.Status} to {newStatus}. Status can only progress forward."
                    };
                }

                // Update status
                state.Status = newStatus;
                state.RailReference = railReference;
                state.VerificationCode = verificationCode;
                state.UpdatedAt = DateTime.UtcNow;

                // Set timestamps based on status
                switch (newStatus)
                {
                    case NodeDeskStatus.VERIFIED:
                        state.VerifiedAt = DateTime.UtcNow;
                        break;
                    case NodeDeskStatus.SETTLED:
                        state.SettledAt = DateTime.UtcNow;
                        break;
                    case NodeDeskStatus.FINAL:
                        state.FinalConfirmedAt = DateTime.UtcNow;
                        break;
                }

                // Add to history
                state.StatusHistory.Add(new NodeDeskStatusChange
                {
                    FromStatus = previousStatus,
                    ToStatus = newStatus,
                    Timestamp = DateTime.UtcNow,
                    RailReference = railReference,
                    VerificationCode = verificationCode,
                    Reason = $"Status updated via PASA rail callback"
                });

                _logger.LogInformation(
                    "Node desk status updated for {KoreId}: {PrevStatus} -> {NewStatus}",
                    koreId, previousStatus, newStatus);

                return new NodeDeskUpdateResult
                {
                    Success = true,
                    KoreId = koreId,
                    PreviousStatus = previousStatus,
                    NewStatus = newStatus,
                    CanNowBeCredited = newStatus >= NodeDeskStatus.VERIFIED,
                    CanNowBePosted = newStatus >= NodeDeskStatus.SETTLED,
                    CanNowProgressVisibility = newStatus >= NodeDeskStatus.FINAL
                };
            }
        }

        public async Task<NodeDeskTrace> GetNodeDeskTraceAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await _auditTrail.LogAsync("NodeDesk.TraceQuery", new
            {
                KoreId = koreId,
                QueryType = "FULL_TRACE",
                Timestamp = DateTime.UtcNow
            });

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    return new NodeDeskTrace
                    {
                        KoreId = koreId,
                        Found = false
                    };
                }

                return new NodeDeskTrace
                {
                    KoreId = koreId,
                    Found = true,
                    Uetr = state.Uetr,
                    Rail = state.Rail,
                    RailCategory = state.RailCategory,
                    Amount = state.Amount,
                    Currency = state.Currency,
                    SourceBank = state.SourceBank,
                    BeneficiaryBank = state.BeneficiaryBank,
                    BeneficiaryAccount = state.BeneficiaryAccount,
                    BeneficiaryName = state.BeneficiaryName,
                    CurrentStatus = state.Status,
                    RailReference = state.RailReference,
                    VerificationCode = state.VerificationCode,
                    SwiftGpiStatus = state.SwiftGpiStatus,
                    CreatedAt = state.CreatedAt,
                    VerifiedAt = state.VerifiedAt,
                    SettledAt = state.SettledAt,
                    FinalConfirmedAt = state.FinalConfirmedAt,
                    StatusHistory = state.StatusHistory,
                    CanBeCredited = state.Status >= NodeDeskStatus.VERIFIED,
                    CanBePosted = state.Status >= NodeDeskStatus.SETTLED,
                    CanProgressVisibility = state.Status >= NodeDeskStatus.FINAL,
                    BeneficiaryBankConfirmed = state.BeneficiaryBankConfirmed,
                    BeneficiaryBankPosted = state.BeneficiaryBankPosted
                };
            }
        }

        public async Task<NodeDeskSubmissionResult> SubmitSwiftGpiToNodeDeskAsync(
            SwiftGpiSubmissionRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Submitting SWIFT gpi international transaction {KoreId} to Node Desk via UETR {Uetr}",
                request.KoreId, request.Uetr);

            var state = new NodeDeskState
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Rail = PasaRail.SWIFT_GPI,
                RailCategory = SettlementRailCategory.SWIFT_GPI_INTERNATIONAL,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceBank = request.SourceBank,
                BeneficiaryBank = request.BeneficiaryBank,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                Status = NodeDeskStatus.SUBMITTED_PENDING,
                SwiftGpiStatus = "PDNG",
                CreatedAt = DateTime.UtcNow,
                StatusHistory = new List<NodeDeskStatusChange>
                {
                    new NodeDeskStatusChange
                    {
                        FromStatus = NodeDeskStatus.NOT_SUBMITTED,
                        ToStatus = NodeDeskStatus.SUBMITTED_PENDING,
                        Timestamp = DateTime.UtcNow,
                        Reason = $"SWIFT gpi international submission via UETR {request.Uetr} ({request.SourceBic} -> {request.BeneficiaryBic})"
                    }
                }
            };

            lock (_lock)
            {
                _nodeDeskStates[request.KoreId] = state;
            }

            await _messageBus.PublishAsync("node-desk-submission", new
            {
                EventType = "SWIFT_GPI_NODE_DESK_SUBMITTED",
                state.KoreId,
                state.Uetr,
                Rail = "SWIFT_GPI",
                RailCategory = "SWIFT_GPI_INTERNATIONAL",
                state.Amount,
                state.Currency,
                SourceBic = request.SourceBic,
                BeneficiaryBic = request.BeneficiaryBic,
                state.Status,
                Timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("NodeDeskSwiftGpiSubmission", new
            {
                state.KoreId,
                state.Uetr,
                Rail = "SWIFT_GPI",
                state.Amount,
                state.Currency,
                SourceBic = request.SourceBic,
                BeneficiaryBic = request.BeneficiaryBic,
                state.Status
            });

            _logger.LogInformation(
                "SWIFT gpi transaction {KoreId} submitted to Node Desk: UETR {Uetr}, Status {Status}",
                request.KoreId, request.Uetr, state.Status);

            return new NodeDeskSubmissionResult
            {
                Success = true,
                KoreId = state.KoreId,
                Status = state.Status,
                Message = $"SWIFT gpi international transaction submitted. UETR: {request.Uetr}. " +
                         "Settlement verification uses SWIFT gpi tracker (ACCC = settled) instead of PASA node desk."
            };
        }

        public async Task<NodeDeskUpdateResult> UpdateSwiftGpiStatusAsync(
            string koreId,
            string gpiStatus,
            string? gpiReference = null,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Updating SWIFT gpi status for {KoreId}: {GpiStatus}",
                koreId, gpiStatus);

            lock (_lock)
            {
                if (!_nodeDeskStates.TryGetValue(koreId, out var state))
                {
                    return new NodeDeskUpdateResult
                    {
                        Success = false,
                        ErrorMessage = $"Transaction {koreId} not found in node desk"
                    };
                }

                if (state.RailCategory != SettlementRailCategory.SWIFT_GPI_INTERNATIONAL)
                {
                    return new NodeDeskUpdateResult
                    {
                        Success = false,
                        ErrorMessage = $"Transaction {koreId} is not a SWIFT gpi transaction (rail: {state.RailCategory})"
                    };
                }

                var previousStatus = state.Status;
                var normalizedGpiStatus = gpiStatus.ToUpperInvariant();
                state.SwiftGpiStatus = normalizedGpiStatus;
                state.RailReference = gpiReference;
                state.UpdatedAt = DateTime.UtcNow;

                var newNodeDeskStatus = MapGpiStatusToNodeDeskStatus(normalizedGpiStatus);

                if (newNodeDeskStatus > state.Status)
                {
                    state.Status = newNodeDeskStatus;

                    switch (newNodeDeskStatus)
                    {
                        case NodeDeskStatus.VERIFIED:
                            state.VerifiedAt = DateTime.UtcNow;
                            break;
                        case NodeDeskStatus.SETTLED:
                            state.SettledAt = DateTime.UtcNow;
                            break;
                        case NodeDeskStatus.FINAL:
                            state.FinalConfirmedAt = DateTime.UtcNow;
                            state.BeneficiaryBankConfirmed = true;
                            state.BeneficiaryBankPosted = true;
                            break;
                    }

                    state.StatusHistory.Add(new NodeDeskStatusChange
                    {
                        FromStatus = previousStatus,
                        ToStatus = newNodeDeskStatus,
                        Timestamp = DateTime.UtcNow,
                        RailReference = gpiReference,
                        Reason = $"SWIFT gpi status update: {normalizedGpiStatus} -> NodeDesk {newNodeDeskStatus}"
                    });
                }

                _logger.LogInformation(
                    "SWIFT gpi status updated for {KoreId}: gpi={GpiStatus}, NodeDesk={PrevStatus}->{NewStatus}",
                    koreId, normalizedGpiStatus, previousStatus, state.Status);

                return new NodeDeskUpdateResult
                {
                    Success = true,
                    KoreId = koreId,
                    PreviousStatus = previousStatus,
                    NewStatus = state.Status,
                    CanNowBeCredited = state.Status >= NodeDeskStatus.VERIFIED,
                    CanNowBePosted = state.Status >= NodeDeskStatus.SETTLED,
                    CanNowProgressVisibility = state.Status >= NodeDeskStatus.FINAL
                };
            }
        }

        private static NodeDeskStatus MapGpiStatusToNodeDeskStatus(string gpiStatus)
        {
            return gpiStatus switch
            {
                "PDNG" => NodeDeskStatus.SUBMITTED_PENDING,
                "ACSP" => NodeDeskStatus.VERIFIED,
                "ACWC" => NodeDeskStatus.VERIFIED,
                "PART" => NodeDeskStatus.VERIFIED,
                "ACCC" => NodeDeskStatus.FINAL,
                "RJCT" => NodeDeskStatus.REJECTED,
                "CANC" => NodeDeskStatus.REJECTED,
                _ => NodeDeskStatus.RECEIVED_PENDING_VERIFICATION
            };
        }
    }

    #region Enums

    /// <summary>
    /// Node Desk Status - tracks PASA rail crossing verification
    /// </summary>
    public enum NodeDeskStatus
    {
        /// <summary>Transaction not submitted to node desk</summary>
        NOT_SUBMITTED = 0,

        /// <summary>Submitted to PASA rail, pending node desk receipt</summary>
        SUBMITTED_PENDING = 1,

        /// <summary>Node desk received, pending verification</summary>
        RECEIVED_PENDING_VERIFICATION = 2,

        /// <summary>Node desk VERIFIED - CREDITED status now allowed</summary>
        VERIFIED = 3,

        /// <summary>Node desk SETTLED - POSTED status now allowed</summary>
        SETTLED = 4,

        /// <summary>Node desk FINAL - Visibility states now allowed</summary>
        FINAL = 5,

        /// <summary>Transaction rejected by node desk</summary>
        REJECTED = -1,

        /// <summary>Transaction failed at node desk</summary>
        FAILED = -2
    }

    /// <summary>
    /// Visibility State - APO progression
    /// </summary>
    public enum VisibilityState
    {
        NOT_VISIBLE = 0,
        VISIBLE = 1,
        DEPENDABLE = 2,
        AVAILABLE = 3,
        SPENDABLE = 4
    }

    /// <summary>
    /// Settlement Rail Type - PASA domestic and international rails
    /// </summary>
    public enum PasaRail
    {
        SAMOS = 1,
        EFT = 2,
        RTC = 3,
        PayShap = 4,
        SASWITCH = 5,
        SWIFT_GPI = 6
    }

    /// <summary>
    /// Settlement rail category - determines which verification path to use
    /// </summary>
    public enum SettlementRailCategory
    {
        PASA_DOMESTIC = 0,
        SWIFT_GPI_INTERNATIONAL = 1
    }

    #endregion

    #region Models

    public class NodeDeskState
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public SettlementRailCategory RailCategory { get; set; } = SettlementRailCategory.PASA_DOMESTIC;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public NodeDeskStatus Status { get; set; }
        public string? RailReference { get; set; }
        public string? VerificationCode { get; set; }
        public string? SwiftGpiStatus { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? FinalConfirmedAt { get; set; }
        public bool BeneficiaryBankConfirmed { get; set; }
        public bool BeneficiaryBankPosted { get; set; }
        public List<NodeDeskStatusChange> StatusHistory { get; set; } = new();
    }

    public class NodeDeskStatusChange
    {
        public NodeDeskStatus FromStatus { get; set; }
        public NodeDeskStatus ToStatus { get; set; }
        public DateTime Timestamp { get; set; }
        public string? RailReference { get; set; }
        public string? VerificationCode { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class NodeDeskSubmissionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string SourceBank { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class NodeDeskSubmissionResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public NodeDeskStatus Status { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class NodeDeskVerificationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool IsAllowed { get; set; }
        public NodeDeskStatus CurrentStatus { get; set; }
        public NodeDeskStatus RequiredStatus { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class NodeDeskStatusResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public NodeDeskStatus Status { get; set; }
        public PasaRail Rail { get; set; }
        public string? RailReference { get; set; }
        public string? VerificationCode { get; set; }
        public DateTime? SubmittedAt { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? FinalConfirmedAt { get; set; }
        public bool CanBeCredited { get; set; }
        public bool CanBePosted { get; set; }
        public bool CanProgressVisibility { get; set; }
    }

    public class NodeDeskUpdateResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public NodeDeskStatus PreviousStatus { get; set; }
        public NodeDeskStatus NewStatus { get; set; }
        public bool CanNowBeCredited { get; set; }
        public bool CanNowBePosted { get; set; }
        public bool CanNowProgressVisibility { get; set; }
    }

    public class NodeDeskTrace
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public PasaRail Rail { get; set; }
        public SettlementRailCategory RailCategory { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceBank { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public NodeDeskStatus CurrentStatus { get; set; }
        public string? RailReference { get; set; }
        public string? VerificationCode { get; set; }
        public string? SwiftGpiStatus { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? VerifiedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? FinalConfirmedAt { get; set; }
        public List<NodeDeskStatusChange> StatusHistory { get; set; } = new();
        public bool CanBeCredited { get; set; }
        public bool CanBePosted { get; set; }
        public bool CanProgressVisibility { get; set; }
        public bool BeneficiaryBankConfirmed { get; set; }
        public bool BeneficiaryBankPosted { get; set; }
    }

    public class SwiftGpiSubmissionRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "EUR";
        public string SourceBank { get; set; } = string.Empty;
        public string SourceBic { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    #endregion
}
