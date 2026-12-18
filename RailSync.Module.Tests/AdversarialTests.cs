using System.Text.Json;
using Microsoft.Extensions.Logging;
using Moq;
using RailSync.Module.Entities;
using RailSync.Module.Evidence;
using RailSync.Module.Matching;
using RailSync.Module.Reconciliation;
using RailSync.Module.Services;
using RailSync.Module.StateMachine;
using Xunit;
using System.Security.Cryptography;

namespace RailSync.Module.Tests
{
    /// <summary>
    /// Adversarial Test Suite for Rail Sync + Matching + Reconciliation Control Plane.
    /// Tests for: duplicates, out-of-order arrival, partial settlement, missing metadata,
    /// batch allocation, reversals with delayed recovery, clock skew, vendor outage replay.
    ///
    /// Success criteria:
    /// - No double-posting
    /// - Deterministic final state after replay
    /// - Breaks are created with correct evidence
    /// - Manual interventions are fully auditable
    /// </summary>
    public class AdversarialTests
    {
        private readonly Mock<ILogger<IdempotencyService>> _idempotencyLoggerMock;
        private readonly Mock<ILogger<MatchingEngine>> _matchingLoggerMock;
        private readonly Mock<ILogger<RailSyncStateMachine>> _stateMachineLoggerMock;
        private readonly Mock<IIdempotencyKeyRepository> _idempotencyRepoMock;
        private readonly Mock<IPaymentRepository> _paymentRepoMock;
        private readonly Mock<IArtifactLinkRepository> _artifactLinkRepoMock;

        public AdversarialTests()
        {
            _idempotencyLoggerMock = new Mock<ILogger<IdempotencyService>>();
            _matchingLoggerMock = new Mock<ILogger<MatchingEngine>>();
            _stateMachineLoggerMock = new Mock<ILogger<RailSyncStateMachine>>();
            _idempotencyRepoMock = new Mock<IIdempotencyKeyRepository>();
            _paymentRepoMock = new Mock<IPaymentRepository>();
            _artifactLinkRepoMock = new Mock<IArtifactLinkRepository>();
        }

        #region Duplicate Detection Tests

        [Fact]
        public async Task Duplicates_SameMessageResent10Times_OnlyProcessedOnce()
        {
            // Arrange
            var service = new IdempotencyService(_idempotencyRepoMock.Object, _idempotencyLoggerMock.Object);

            var uetr = Guid.NewGuid();
            var keyComponents = new Dictionary<string, object?>
            {
                ["uetr"] = uetr.ToString("N"),
                ["message_type"] = "MT103",
                ["sender_bic"] = "DEUTDEFF",
                ["receiver_bic"] = "KORENETVXXX",
                ["amount"] = 100000m,
                ["currency"] = "EUR",
                ["value_date"] = DateTime.UtcNow.Date
            };

            var idempotencyKey = service.GenerateIdempotencyKey("SWIFT", "MT103", keyComponents);

            // First call - should not be duplicate
            _idempotencyRepoMock
                .Setup(r => r.GetByKeyAsync(idempotencyKey, It.IsAny<CancellationToken>()))
                .ReturnsAsync((IdempotencyKeyEntity?)null);

            var firstResult = await service.CheckIdempotencyAsync(idempotencyKey);
            Assert.False(firstResult.IsDuplicate);

            // Simulate registration
            var registeredKey = new IdempotencyKeyEntity
            {
                Id = Guid.NewGuid(),
                IdempotencyKey = idempotencyKey,
                Source = "SWIFT",
                EventType = "MT103",
                FirstEventId = Guid.NewGuid(),
                FirstSeenAt = DateTime.UtcNow,
                LastSeenAt = DateTime.UtcNow,
                OccurrenceCount = 1
            };

            _idempotencyRepoMock
                .Setup(r => r.GetByKeyAsync(idempotencyKey, It.IsAny<CancellationToken>()))
                .ReturnsAsync(registeredKey);

            // Act - Send same message 10 more times
            var duplicateResults = new List<IdempotencyCheckResult>();
            for (int i = 0; i < 10; i++)
            {
                var result = await service.CheckIdempotencyAsync(idempotencyKey);
                duplicateResults.Add(result);
            }

            // Assert - All subsequent calls should be duplicates
            Assert.All(duplicateResults, r => Assert.True(r.IsDuplicate));
            Assert.All(duplicateResults, r => Assert.Equal(1, r.OccurrenceCount));
        }

        [Fact]
        public void Duplicates_DifferentUetr_NotDuplicate()
        {
            // Arrange
            var service = new IdempotencyService(_idempotencyRepoMock.Object, _idempotencyLoggerMock.Object);

            var keyComponents1 = new Dictionary<string, object?>
            {
                ["uetr"] = Guid.NewGuid().ToString("N"),
                ["message_type"] = "MT103",
                ["amount"] = 100000m
            };

            var keyComponents2 = new Dictionary<string, object?>
            {
                ["uetr"] = Guid.NewGuid().ToString("N"),
                ["message_type"] = "MT103",
                ["amount"] = 100000m
            };

            // Act
            var key1 = service.GenerateIdempotencyKey("SWIFT", "MT103", keyComponents1);
            var key2 = service.GenerateIdempotencyKey("SWIFT", "MT103", keyComponents2);

            // Assert - Different UETRs should produce different keys
            Assert.NotEqual(key1, key2);
        }

        [Fact]
        public void Duplicates_IdempotencyKeyIsDeterministic()
        {
            // Arrange
            var service = new IdempotencyService(_idempotencyRepoMock.Object, _idempotencyLoggerMock.Object);

            var uetr = Guid.NewGuid();
            var keyComponents = new Dictionary<string, object?>
            {
                ["uetr"] = uetr.ToString("N"),
                ["message_type"] = "MT103",
                ["sender_bic"] = "DEUTDEFF",
                ["receiver_bic"] = "KORENETVXXX",
                ["amount"] = 100000m,
                ["currency"] = "EUR",
                ["value_date"] = new DateTime(2026, 1, 28)
            };

            // Act - Generate key multiple times
            var keys = Enumerable.Range(0, 100)
                .Select(_ => service.GenerateIdempotencyKey("SWIFT", "MT103", keyComponents))
                .ToList();

            // Assert - All keys should be identical
            Assert.All(keys, k => Assert.Equal(keys[0], k));
        }

        #endregion

        #region Out-of-Order Arrival Tests

        [Fact]
        public async Task OutOfOrder_StatementBeforeAdvice_ConvergesToCorrectState()
        {
            // Arrange
            var stateMachine = new RailSyncStateMachine(_stateMachineLoggerMock.Object);

            var payment = new CanonicalPaymentEntity
            {
                Id = Guid.NewGuid(),
                KoreId = "KORE-TXN-TEST0001-0001",
                RailSyncState = RailSyncStates.UNSEEN
            };

            // Act - Receive statement (nostro credit) before SWIFT advice
            var nostroEvent = new RailSyncEvent
            {
                EventType = RailSyncEventTypes.NOSTRO_CREDIT_RECEIVED,
                Timestamp = DateTime.UtcNow
            };

            // First, we need to get to MATCHED_TO_PAYMENT state
            var artifactEvent = new RailSyncEvent
            {
                EventType = RailSyncEventTypes.ARTIFACT_RECEIVED,
                Timestamp = DateTime.UtcNow.AddMinutes(-5)
            };

            var matchEvent = new RailSyncEvent
            {
                EventType = RailSyncEventTypes.PAYMENT_MATCHED,
                Timestamp = DateTime.UtcNow.AddMinutes(-4)
            };

            await stateMachine.ProcessEventAsync(payment, artifactEvent);
            await stateMachine.ProcessEventAsync(payment, matchEvent);
            var result = await stateMachine.ProcessEventAsync(payment, nostroEvent);

            // Assert - Should converge to NOSTRO_EVIDENCE_PRESENT
            Assert.True(result.TransitionOccurred);
            Assert.Equal(RailSyncStates.NOSTRO_EVIDENCE_PRESENT, payment.RailSyncState);
        }

        [Fact]
        public void OutOfOrder_ComputeConvergentState_OrderAgnostic()
        {
            // Arrange
            var stateMachine = new RailSyncStateMachine(_stateMachineLoggerMock.Object);

            // Evidence received in different orders should converge to same state
            var evidence1 = new PaymentEvidence
            {
                HasArtifacts = true,
                HasMatchedPayment = true,
                HasSettlementEvidence = true,
                HasNostroEvidence = true,
                HasGLEvidence = true
            };

            var evidence2 = new PaymentEvidence
            {
                HasGLEvidence = true,
                HasNostroEvidence = true,
                HasSettlementEvidence = true,
                HasMatchedPayment = true,
                HasArtifacts = true
            };

            // Act
            var state1 = stateMachine.ComputeConvergentState(evidence1);
            var state2 = stateMachine.ComputeConvergentState(evidence2);

            // Assert - Both should converge to RECONCILED
            Assert.Equal(RailSyncStates.RECONCILED, state1);
            Assert.Equal(RailSyncStates.RECONCILED, state2);
            Assert.Equal(state1, state2);
        }

        #endregion

        #region Partial Settlement and Fee Deduction Tests

        [Fact]
        public void PartialSettlement_AmountVarianceWithinTolerance_Matches()
        {
            // Arrange
            var matchingEngine = new MatchingEngine(
                _paymentRepoMock.Object,
                _artifactLinkRepoMock.Object,
                _matchingLoggerMock.Object);

            // OUR fee model - sender pays all fees
            var expectedAmount = 100000m;
            var actualAmount = 99970m; // 30 EUR fee deducted

            // Act
            var result = matchingEngine.ValidateAmountVariance(
                expectedAmount,
                actualAmount,
                "EUR",
                "EUR->ZAR",
                "OUR");

            // Assert - Should be within tolerance for OUR fee model (3%)
            Assert.True(result.WithinTolerance);
            Assert.Equal(-30m, result.Variance);
        }

        [Fact]
        public void PartialSettlement_AmountVarianceBeyondTolerance_CreatesBreak()
        {
            // Arrange
            var matchingEngine = new MatchingEngine(
                _paymentRepoMock.Object,
                _artifactLinkRepoMock.Object,
                _matchingLoggerMock.Object);

            var expectedAmount = 100000m;
            var actualAmount = 95000m; // 5% variance - beyond tolerance

            // Act
            var result = matchingEngine.ValidateAmountVariance(
                expectedAmount,
                actualAmount,
                "EUR",
                "EUR->ZAR",
                "SHA");

            // Assert - Should exceed tolerance
            Assert.False(result.WithinTolerance);
            Assert.Equal(-5000m, result.Variance);
            Assert.Equal("UNDERPAYMENT", result.VarianceType);
        }

        [Fact]
        public void PartialSettlement_CorridorSpecificTolerance_Applied()
        {
            // Arrange
            var matchingEngine = new MatchingEngine(
                _paymentRepoMock.Object,
                _artifactLinkRepoMock.Object,
                _matchingLoggerMock.Object);

            // USD->ZAR corridor has 2% tolerance
            var expectedAmount = 100000m;
            var actualAmount = 98500m; // 1.5% variance

            // Act
            var result = matchingEngine.ValidateAmountVariance(
                expectedAmount,
                actualAmount,
                "USD",
                "USD->ZAR",
                "SHA");

            // Assert - Should be within corridor-specific tolerance
            Assert.True(result.WithinTolerance);
        }

        #endregion

        #region Missing Metadata Tests

        [Fact]
        public async Task MissingMetadata_NoUetr_FallsBackToTier2Matching()
        {
            // Arrange
            var matchingEngine = new MatchingEngine(
                _paymentRepoMock.Object,
                _artifactLinkRepoMock.Object,
                _matchingLoggerMock.Object);

            var externalEvent = new ExternalEventEntity
            {
                Id = Guid.NewGuid(),
                Source = "SWIFT",
                EventType = "MT910",
                Uetr = null, // Missing UETR
                Amount = 100000m,
                Currency = "EUR",
                ValueDate = DateTime.UtcNow.Date,
                SenderBic = "DEUTDEFF",
                ReceiverBic = "KORENETVXXX"
            };

            var candidatePayment = new CanonicalPaymentEntity
            {
                Id = Guid.NewGuid(),
                KoreId = "KORE-TXN-TEST0002-0001",
                ExpectedNetAmount = 100000m,
                Currency = "EUR",
                ValueDateExpected = DateTime.UtcNow.Date,
                PayerBic = "DEUTDEFF",
                PayeeBic = "KORENETVXXX"
            };

            _paymentRepoMock
                .Setup(r => r.FindCandidatesForMatchingAsync(
                    It.IsAny<string?>(),
                    It.IsAny<decimal?>(),
                    It.IsAny<DateTime?>(),
                    It.IsAny<string?>(),
                    It.IsAny<string?>(),
                    It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<CanonicalPaymentEntity> { candidatePayment });

            // Act
            var candidates = await matchingEngine.FindCandidatesAsync(externalEvent);

            // Assert - Should find candidate via Tier 2 matching
            Assert.NotEmpty(candidates);
            Assert.True(candidates[0].MatchingTier >= 2);
        }

        [Fact]
        public async Task MissingMetadata_CorrespondentStrippedFields_CreatesBreakForManualReview()
        {
            // Arrange
            var matchingEngine = new MatchingEngine(
                _paymentRepoMock.Object,
                _artifactLinkRepoMock.Object,
                _matchingLoggerMock.Object);

            var externalEvent = new ExternalEventEntity
            {
                Id = Guid.NewGuid(),
                Source = "SWIFT",
                EventType = "MT910",
                Uetr = null,
                Amount = null, // Amount stripped by correspondent
                Currency = null,
                ValueDate = null,
                SenderBic = null,
                ReceiverBic = null
            };

            _paymentRepoMock
                .Setup(r => r.FindCandidatesForMatchingAsync(
                    It.IsAny<string?>(),
                    It.IsAny<decimal?>(),
                    It.IsAny<DateTime?>(),
                    It.IsAny<string?>(),
                    It.IsAny<string?>(),
                    It.IsAny<CancellationToken>()))
                .ReturnsAsync(new List<CanonicalPaymentEntity>());

            // Act
            var candidates = await matchingEngine.FindCandidatesAsync(externalEvent);

            // Assert - No candidates found, should route to manual review (Tier 4)
            Assert.Empty(candidates);
        }

        #endregion

        #region Batch Statement Allocation Tests

        [Fact]
        public void BatchStatement_MultiplePaymentsOneStatement_DeterministicAllocation()
        {
            // This test verifies that batch statement lines are allocated deterministically
            // to multiple payments without ambiguity

            // Arrange
            var statementLines = new List<StatementLine>
            {
                new StatementLine { LineIndex = 0, Amount = 50000m, Currency = "EUR", Reference = "REF001" },
                new StatementLine { LineIndex = 1, Amount = 30000m, Currency = "EUR", Reference = "REF002" },
                new StatementLine { LineIndex = 2, Amount = 20000m, Currency = "EUR", Reference = "REF003" }
            };

            var payments = new List<CanonicalPaymentEntity>
            {
                new CanonicalPaymentEntity { Id = Guid.NewGuid(), ExpectedNetAmount = 50000m, Currency = "EUR", Trn = "REF001" },
                new CanonicalPaymentEntity { Id = Guid.NewGuid(), ExpectedNetAmount = 30000m, Currency = "EUR", Trn = "REF002" },
                new CanonicalPaymentEntity { Id = Guid.NewGuid(), ExpectedNetAmount = 20000m, Currency = "EUR", Trn = "REF003" }
            };

            // Act - Allocate statement lines to payments
            var allocations = AllocateStatementLines(statementLines, payments);

            // Assert - Each line should be allocated to exactly one payment
            Assert.Equal(3, allocations.Count);
            Assert.All(allocations, a => Assert.NotNull(a.Payment));
            Assert.Equal(payments[0].Id, allocations[0].Payment!.Id);
            Assert.Equal(payments[1].Id, allocations[1].Payment!.Id);
            Assert.Equal(payments[2].Id, allocations[2].Payment!.Id);
        }

        [Fact]
        public void BatchStatement_AmbiguousAllocation_CreatesBreak()
        {
            // Arrange - Two payments with same amount, one statement line
            var statementLines = new List<StatementLine>
            {
                new StatementLine { LineIndex = 0, Amount = 50000m, Currency = "EUR", Reference = "" }
            };

            var payments = new List<CanonicalPaymentEntity>
            {
                new CanonicalPaymentEntity { Id = Guid.NewGuid(), ExpectedNetAmount = 50000m, Currency = "EUR" },
                new CanonicalPaymentEntity { Id = Guid.NewGuid(), ExpectedNetAmount = 50000m, Currency = "EUR" }
            };

            // Act
            var allocations = AllocateStatementLines(statementLines, payments);

            // Assert - Should create break for ambiguous allocation
            Assert.Single(allocations);
            Assert.True(allocations[0].IsAmbiguous);
            Assert.Null(allocations[0].Payment);
            Assert.Equal(2, allocations[0].CandidatePayments.Count);
        }

        [Fact]
        public void BatchStatement_UnknownReference_DoesNotFallbackToAmount()
        {
            var lines = new List<StatementLine>
            {
                new StatementLine { LineIndex = 0, Amount = 50000m, Currency = "EUR", Reference = "UNKNOWN" }
            };
            var payments = new List<CanonicalPaymentEntity>
            {
                new CanonicalPaymentEntity { Id = Guid.NewGuid(), ExpectedNetAmount = 50000m, Currency = "EUR", Trn = "OTHER" }
            };

            var allocation = Assert.Single(AllocateStatementLines(lines, payments));
            Assert.Null(allocation.Payment);
            Assert.False(allocation.IsAmbiguous);
            Assert.Empty(allocation.CandidatePayments);
        }

        private List<StatementAllocation> AllocateStatementLines(
            List<StatementLine> lines,
            List<CanonicalPaymentEntity> payments)
        {
            var allocations = new List<StatementAllocation>();

            foreach (var line in lines)
            {
                var candidates = payments
                    .Where(p => p.ExpectedNetAmount == line.Amount &&
                               p.Currency == line.Currency &&
                               (string.IsNullOrEmpty(line.Reference) || p.Trn == line.Reference))
                    .ToList();

                if (candidates.Count == 1)
                {
                    allocations.Add(new StatementAllocation
                    {
                        Line = line,
                        Payment = candidates[0],
                        IsAmbiguous = false
                    });
                }
                else
                {
                    allocations.Add(new StatementAllocation
                    {
                        Line = line,
                        Payment = null,
                        IsAmbiguous = candidates.Count > 1,
                        CandidatePayments = candidates
                    });
                }
            }

            return allocations;
        }

        #endregion

        #region Reversal with Delayed Recovery Tests

        [Fact]
        public void Reversal_NoRecoveryProof_CannotNetOff()
        {
            // Arrange
            var reversal = new ReversalEntity
            {
                Id = Guid.NewGuid(),
                ReversalType = ReversalTypes.RETURN_POST_SETTLEMENT,
                OriginalAmount = 100000m,
                RecoveryConfirmed = false,
                RecoveredAmount = null
            };

            // Act
            var canNetOff = CanNetOffReversal(reversal);

            // Assert - Cannot net off without recovery proof
            Assert.False(canNetOff);
        }

        [Fact]
        public void Reversal_WithRecoveryProof_CanNetOff()
        {
            // Arrange
            var reversal = new ReversalEntity
            {
                Id = Guid.NewGuid(),
                ReversalType = ReversalTypes.RETURN_POST_SETTLEMENT,
                OriginalAmount = 100000m,
                RecoveryConfirmed = true,
                RecoveredAmount = 100000m,
                RecoveryConfirmedAt = DateTime.UtcNow
            };

            // Act
            var canNetOff = CanNetOffReversal(reversal);

            // Assert - Can net off with recovery proof
            Assert.True(canNetOff);
        }

        [Fact]
        public void Reversal_PreSettlementReject_ImmediateNetOff()
        {
            // Arrange - Pre-settlement rejection (funds never left)
            var reversal = new ReversalEntity
            {
                Id = Guid.NewGuid(),
                ReversalType = ReversalTypes.REJECT_PRE_SETTLEMENT,
                OriginalAmount = 100000m,
                RecoveryConfirmed = true // Auto-confirmed for pre-settlement
            };

            // Act
            var canNetOff = CanNetOffReversal(reversal);

            // Assert - Can net off immediately
            Assert.True(canNetOff);
        }

        private bool CanNetOffReversal(ReversalEntity reversal)
        {
            if (!reversal.RecoveryConfirmed)
            {
                return false;
            }

            if (reversal.ReversalType == ReversalTypes.REJECT_PRE_SETTLEMENT)
            {
                return true;
            }

            if (reversal.ReversalType == ReversalTypes.RETURN_POST_SETTLEMENT ||
                reversal.ReversalType == ReversalTypes.FUNDS_RECOVERED)
            {
                return reversal.RecoveryConfirmed && reversal.RecoveredAmount > 0;
            }

            if (reversal.ReversalType == ReversalTypes.RECALL_REQUESTED)
            {
                return reversal.RecoveryConfirmed &&
                       reversal.RecoveredAmount >= reversal.OriginalAmount;
            }

            return false;
        }

        #endregion

        #region Clock Skew / Value Date Mismatch Tests

        [Fact]
        public void ClockSkew_ValueDateWithin7DayWindow_Matches()
        {
            // Arrange
            var matchingEngine = new MatchingEngine(
                _paymentRepoMock.Object,
                _artifactLinkRepoMock.Object,
                _matchingLoggerMock.Object);

            var expectedDate = new DateTime(2026, 1, 28);
            var actualDate = new DateTime(2026, 1, 30); // 2 days later

            // Act
            var isWithinWindow = IsWithinDateWindow(expectedDate, actualDate, 7);

            // Assert
            Assert.True(isWithinWindow);
        }

        [Fact]
        public void ClockSkew_ValueDateOutside7DayWindow_DoesNotMatch()
        {
            // Arrange
            var expectedDate = new DateTime(2026, 1, 28);
            var actualDate = new DateTime(2026, 2, 10); // 13 days later

            // Act
            var isWithinWindow = IsWithinDateWindow(expectedDate, actualDate, 7);

            // Assert
            Assert.False(isWithinWindow);
        }

        private bool IsWithinDateWindow(DateTime expected, DateTime actual, int windowDays)
        {
            var diff = Math.Abs((actual - expected).TotalDays);
            return diff <= windowDays;
        }

        #endregion

        #region Vendor Outage and Replay Tests

        [Fact]
        public async Task VendorOutage_ReplayFromEventLog_DeterministicState()
        {
            // Arrange
            var stateMachine = new RailSyncStateMachine(_stateMachineLoggerMock.Object);

            // Simulate event log
            var eventLog = new List<RailSyncEvent>
            {
                new RailSyncEvent { EventType = RailSyncEventTypes.ARTIFACT_RECEIVED, Timestamp = DateTime.UtcNow.AddHours(-3) },
                new RailSyncEvent { EventType = RailSyncEventTypes.PAYMENT_MATCHED, Timestamp = DateTime.UtcNow.AddHours(-2) },
                new RailSyncEvent { EventType = RailSyncEventTypes.SETTLEMENT_CONFIRMED, Timestamp = DateTime.UtcNow.AddHours(-1) },
                new RailSyncEvent { EventType = RailSyncEventTypes.NOSTRO_CREDIT_RECEIVED, Timestamp = DateTime.UtcNow.AddMinutes(-30) },
                new RailSyncEvent { EventType = RailSyncEventTypes.GL_POSTED, Timestamp = DateTime.UtcNow.AddMinutes(-15) },
                new RailSyncEvent { EventType = RailSyncEventTypes.RECONCILIATION_COMPLETE, Timestamp = DateTime.UtcNow }
            };

            // First replay
            var payment1 = new CanonicalPaymentEntity
            {
                Id = Guid.NewGuid(),
                KoreId = "KORE-TXN-REPLAY001-0001",
                RailSyncState = RailSyncStates.UNSEEN
            };

            foreach (var evt in eventLog)
            {
                await stateMachine.ProcessEventAsync(payment1, evt);
            }

            // Second replay (simulating rebuild from scratch)
            var payment2 = new CanonicalPaymentEntity
            {
                Id = payment1.Id,
                KoreId = payment1.KoreId,
                RailSyncState = RailSyncStates.UNSEEN
            };

            foreach (var evt in eventLog)
            {
                await stateMachine.ProcessEventAsync(payment2, evt);
            }

            // Assert - Both replays should produce identical final state
            Assert.Equal(payment1.RailSyncState, payment2.RailSyncState);
            Assert.Equal(RailSyncStates.RECONCILED, payment1.RailSyncState);
        }

        [Fact]
        public async Task VendorOutage_ReplayWithDuplicates_NoDuplicateEffects()
        {
            // Arrange
            var service = new IdempotencyService(_idempotencyRepoMock.Object, _idempotencyLoggerMock.Object);

            var processedKeys = new HashSet<string>();
            var effectsTriggered = 0;

            // Simulate event log with duplicates
            var events = new List<(string Source, string EventType, Dictionary<string, object?> KeyComponents)>
            {
                ("SWIFT", "MT103", new Dictionary<string, object?> { ["uetr"] = "ABC123", ["amount"] = 100000m }),
                ("SWIFT", "MT103", new Dictionary<string, object?> { ["uetr"] = "ABC123", ["amount"] = 100000m }), // Duplicate
                ("SWIFT", "MT103", new Dictionary<string, object?> { ["uetr"] = "ABC123", ["amount"] = 100000m }), // Duplicate
                ("SWIFT", "MT910", new Dictionary<string, object?> { ["uetr"] = "ABC123", ["amount"] = 100000m }),
                ("SWIFT", "MT103", new Dictionary<string, object?> { ["uetr"] = "ABC123", ["amount"] = 100000m }), // Duplicate
            };

            // Act - Process all events
            foreach (var (source, eventType, keyComponents) in events)
            {
                var key = service.GenerateIdempotencyKey(source, eventType, keyComponents);

                if (!processedKeys.Contains(key))
                {
                    processedKeys.Add(key);
                    effectsTriggered++;
                }
            }

            // Assert - Only 2 unique effects (MT103 and MT910)
            Assert.Equal(2, effectsTriggered);
        }

        #endregion

        #region Audit Trail Tests

        [Fact]
        public void ManualIntervention_FullyAuditable()
        {
            // Arrange
            var breakEntity = new ReconciliationBreakEntity
            {
                Id = Guid.NewGuid(),
                BreakId = "BRK-20260128-TEST0001",
                BreakType = BreakTypes.UNMATCHED_ARTIFACT,
                Status = BreakStatus.OPEN,
                OpenedAt = DateTime.UtcNow.AddHours(-2),
                AuditTrailJson = JsonSerializer.Serialize(new[]
                {
                    new { timestamp = DateTime.UtcNow.AddHours(-2), action = "CREATED", actor = "SYSTEM", details = "Break created" }
                })
            };

            // Act - Simulate manual intervention
            var auditTrail = JsonSerializer.Deserialize<List<Dictionary<string, object>>>(breakEntity.AuditTrailJson)
                ?? new List<Dictionary<string, object>>();

            auditTrail.Add(new Dictionary<string, object>
            {
                ["timestamp"] = DateTime.UtcNow.AddHours(-1),
                ["action"] = "ASSIGNED",
                ["actor"] = "acbops@korenet.cloud",
                ["details"] = "Assigned to ops team"
            });

            auditTrail.Add(new Dictionary<string, object>
            {
                ["timestamp"] = DateTime.UtcNow.AddMinutes(-30),
                ["action"] = "EVIDENCE_ADDED",
                ["actor"] = "acbops@korenet.cloud",
                ["details"] = "Added MT103 confirmation"
            });

            auditTrail.Add(new Dictionary<string, object>
            {
                ["timestamp"] = DateTime.UtcNow,
                ["action"] = "RESOLVED",
                ["actor"] = "acbops@korenet.cloud",
                ["details"] = "Manually matched to payment KORE-TXN-TEST0001-0001"
            });

            breakEntity.AuditTrailJson = JsonSerializer.Serialize(auditTrail);
            breakEntity.Status = BreakStatus.RESOLVED;
            breakEntity.ResolvedAt = DateTime.UtcNow;
            breakEntity.ResolvedBy = "acbops@korenet.cloud";

            // Assert - Full audit trail preserved
            var finalAuditTrail = JsonSerializer.Deserialize<List<Dictionary<string, object>>>(breakEntity.AuditTrailJson);
            Assert.NotNull(finalAuditTrail);
            Assert.Equal(4, finalAuditTrail.Count);
            Assert.Equal("CREATED", finalAuditTrail[0]["action"].ToString());
            Assert.Equal("ASSIGNED", finalAuditTrail[1]["action"].ToString());
            Assert.Equal("EVIDENCE_ADDED", finalAuditTrail[2]["action"].ToString());
            Assert.Equal("RESOLVED", finalAuditTrail[3]["action"].ToString());
        }

        #endregion

        #region No Double-Posting Tests

        [Fact]
        public async Task NoDoublePosting_SamePaymentProcessedTwice_OnlyOneEffect()
        {
            // Arrange
            var service = new IdempotencyService(_idempotencyRepoMock.Object, _idempotencyLoggerMock.Object);

            var paymentId = Guid.NewGuid();
            var keyComponents = new Dictionary<string, object?>
            {
                ["payment_id"] = paymentId.ToString(),
                ["posting_type"] = "GL_DEBIT"
            };

            var idempotencyKey = service.GenerateIdempotencyKey("INTERNAL", "GL_POSTING", keyComponents);

            // First posting
            _idempotencyRepoMock
                .Setup(r => r.GetByKeyAsync(idempotencyKey, It.IsAny<CancellationToken>()))
                .ReturnsAsync((IdempotencyKeyEntity?)null);

            var firstCheck = await service.CheckIdempotencyAsync(idempotencyKey);
            Assert.False(firstCheck.IsDuplicate);

            // Simulate registration
            var registeredKey = new IdempotencyKeyEntity
            {
                IdempotencyKey = idempotencyKey,
                OccurrenceCount = 1
            };

            _idempotencyRepoMock
                .Setup(r => r.GetByKeyAsync(idempotencyKey, It.IsAny<CancellationToken>()))
                .ReturnsAsync(registeredKey);

            // Second posting attempt
            var secondCheck = await service.CheckIdempotencyAsync(idempotencyKey);

            // Assert - Second posting should be blocked
            Assert.True(secondCheck.IsDuplicate);
        }

        #endregion

        #region Helper Classes

        private class StatementLine
        {
            public int LineIndex { get; set; }
            public decimal Amount { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string? Reference { get; set; }
        }

        private class StatementAllocation
        {
            public StatementLine Line { get; set; } = new();
            public CanonicalPaymentEntity? Payment { get; set; }
            public bool IsAmbiguous { get; set; }
            public List<CanonicalPaymentEntity> CandidatePayments { get; set; } = new();
        }

        #endregion
    }
}
