using Microsoft.Extensions.Logging;
using Moq;
using KoreReconcile.Core.Domain;
using KoreReconcile.Core.StateMachine;
using System.Security.Cryptography;

namespace KoreReconcile.Tests
{
    public class StateMachineTests
    {
        private readonly IReconcileStateMachine _stateMachine;

        public StateMachineTests()
        {
            var logger = new Mock<ILogger<ReconcileStateMachine>>();
            _stateMachine = new ReconcileStateMachine(logger.Object);
        }

        [Fact]
        public void ProcessEvent_NewToAckReceived_TransitionsCorrectly()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.NEW,
                EventType = ReconcileEvents.ACK_OBSERVED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.ACK_RECEIVED, result.NewState);
            Assert.False(result.EscalationRequired);
        }

        [Fact]
        public void ProcessEvent_AckReceivedToDebitConfirmed_TransitionsCorrectly()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.ACK_RECEIVED,
                EventType = ReconcileEvents.DEBIT_OBSERVED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.DEBIT_CONFIRMED, result.NewState);
        }

        [Fact]
        public void ProcessEvent_AckReceivedTimeoutBreached_TransitionsToHoldAndEscalates()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.ACK_RECEIVED,
                EventType = ReconcileEvents.TIMEOUT_BREACHED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED, result.NewState);
            Assert.True(result.EscalationRequired);
            Assert.Equal(EscalationTarget.Sender, result.EscalationTarget);
        }

        [Fact]
        public void ProcessEvent_MismatchDetected_TransitionsToHoldUetrMismatch()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.DEBIT_CONFIRMED,
                EventType = ReconcileEvents.MISMATCH_DETECTED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.HOLD_UETR_MISMATCH_OR_TRUNCATED, result.NewState);
            Assert.True(result.EscalationRequired);
        }

        [Fact]
        public void ProcessEvent_DuplicateSuspected_TransitionsToHoldPossibleDuplicate()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.NEW,
                EventType = ReconcileEvents.DUPLICATE_SUSPECTED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.HOLD_POSSIBLE_DUPLICATE, result.NewState);
        }

        [Fact]
        public void ProcessEvent_CreditObserved_TransitionsToCreditPosted()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.BENEFICIARY_INBOUND_VISIBLE,
                EventType = ReconcileEvents.CREDIT_OBSERVED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.CREDIT_POSTED, result.NewState);
            Assert.False(result.EscalationRequired);
        }

        [Fact]
        public void ProcessEvent_InvalidTransition_ReturnsFalse()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.SETTLED_FINAL,
                EventType = ReconcileEvents.ACK_OBSERVED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.False(result.Success);
        }

        [Fact]
        public void ProcessEvent_ManualOverride_TransitionsToDebitConfirmed()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.HOLD_SENDER_NOSTRO_NOT_DEBITED,
                EventType = ReconcileEvents.MANUAL_OVERRIDE,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                OperatorId = "OPERATOR_001",
                OperatorReason = "Manual resolution confirmed",
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.DEBIT_CONFIRMED, result.NewState);
        }

        [Fact]
        public void CanTransition_ValidTransition_ReturnsTrue()
        {
            var canTransition = _stateMachine.CanTransition(ReconcileStates.NEW, ReconcileEvents.ACK_OBSERVED);
            Assert.True(canTransition);
        }

        [Fact]
        public void CanTransition_InvalidTransition_ReturnsFalse()
        {
            var canTransition = _stateMachine.CanTransition(ReconcileStates.SETTLED_FINAL, ReconcileEvents.ACK_OBSERVED);
            Assert.False(canTransition);
        }

        [Fact]
        public void GetValidEventsForState_NewState_ReturnsExpectedEvents()
        {
            var events = _stateMachine.GetValidEventsForState(ReconcileStates.NEW).ToList();

            Assert.Contains(ReconcileEvents.ACK_OBSERVED, events);
            Assert.Contains(ReconcileEvents.DUPLICATE_SUSPECTED, events);
        }

        [Fact]
        public void ProcessEvent_CorrespondentInFlightTimeout_TransitionsToHoldCorrespondentRecon()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.CORRESPONDENT_IN_FLIGHT,
                EventType = ReconcileEvents.TIMEOUT_BREACHED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.HOLD_CORRESPONDENT_RECON, result.NewState);
            Assert.True(result.EscalationRequired);
            Assert.Equal(EscalationTarget.Correspondent, result.EscalationTarget);
        }

        [Fact]
        public void ProcessEvent_GpiObserved_TransitionsToCorrespondentInFlight()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.DEBIT_CONFIRMED,
                EventType = ReconcileEvents.GPI_OBSERVED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.CORRESPONDENT_IN_FLIGHT, result.NewState);
        }

        [Fact]
        public void ProcessEvent_InboundObserved_TransitionsToBeneficiaryInboundVisible()
        {
            var request = new StateTransitionRequest
            {
                TransactionId = 1,
                CurrentState = ReconcileStates.CORRESPONDENT_IN_FLIGHT,
                EventType = ReconcileEvents.INBOUND_OBSERVED,
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                Timestamp = DateTime.UtcNow
            };

            var result = _stateMachine.ProcessEvent(request);

            Assert.True(result.Success);
            Assert.Equal(ReconcileStates.BENEFICIARY_INBOUND_VISIBLE, result.NewState);
        }
    }
}
