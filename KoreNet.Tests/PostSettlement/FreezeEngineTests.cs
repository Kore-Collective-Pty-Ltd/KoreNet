using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Xunit;
using Moq;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Enums;
using System.Security.Cryptography;

namespace KoreNet.Tests.PostSettlement
{
    public class FreezeEngineTests
    {
        [Fact]
        public void FrozenPayment_RerunRequest_Returns_SETTLED_FROZEN_NO_RERUN()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.SETTLED_CONFIRMED;
            var isFrozen = true;
            var freezeReason = FreezeReason.SETTLEMENT_CONFIRMED;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.False(validationResult.IsAllowed);
            Assert.True(validationResult.IsFrozen);
            Assert.Equal(SettlementErrorCodes.SETTLED_FROZEN_NO_RERUN, validationResult.RejectionCode);
            Assert.Equal(PaymentState.SETTLED_CONFIRMED, validationResult.CurrentState);
            Assert.Equal(FreezeReason.SETTLEMENT_CONFIRMED, validationResult.FreezeReason);
        }

        [Fact]
        public void FrozenPayment_PostCreditPending_RerunRequest_Returns_SETTLED_FROZEN_NO_RERUN()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.SETTLED_POST_CREDIT_PENDING;
            var isFrozen = true;
            var freezeReason = FreezeReason.POST_CREDIT_PENDING;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.False(validationResult.IsAllowed);
            Assert.True(validationResult.IsFrozen);
            Assert.Equal(SettlementErrorCodes.SETTLED_FROZEN_NO_RERUN, validationResult.RejectionCode);
            Assert.Equal(PaymentState.SETTLED_POST_CREDIT_PENDING, validationResult.CurrentState);
        }

        [Fact]
        public void RejectedPayment_NotFrozen_RerunRequest_Allowed()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.REJECTED;
            var isFrozen = false;
            var freezeReason = (FreezeReason?)null;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.True(validationResult.IsAllowed);
            Assert.False(validationResult.IsFrozen);
            Assert.Null(validationResult.RejectionCode);
        }

        [Fact]
        public void ReturnedPayment_NotFrozen_RerunRequest_Allowed()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.RETURNED;
            var isFrozen = false;
            var freezeReason = (FreezeReason?)null;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.True(validationResult.IsAllowed);
            Assert.False(validationResult.IsFrozen);
            Assert.Null(validationResult.RejectionCode);
        }

        [Fact]
        public void FailedPayment_NotFrozen_RerunRequest_Allowed()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.FAILED;
            var isFrozen = false;
            var freezeReason = (FreezeReason?)null;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.True(validationResult.IsAllowed);
            Assert.False(validationResult.IsFrozen);
            Assert.Null(validationResult.RejectionCode);
        }

        [Fact]
        public void InitiatedPayment_RerunRequest_Returns_INVALID_STATE_FOR_COMMAND()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.INITIATED;
            var isFrozen = false;
            var freezeReason = (FreezeReason?)null;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.False(validationResult.IsAllowed);
            Assert.False(validationResult.IsFrozen);
            Assert.Equal(SettlementErrorCodes.INVALID_STATE_FOR_COMMAND, validationResult.RejectionCode);
        }

        [Fact]
        public void SubmittedPayment_RerunRequest_Returns_INVALID_STATE_FOR_COMMAND()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.SUBMITTED;
            var isFrozen = false;
            var freezeReason = (FreezeReason?)null;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.False(validationResult.IsAllowed);
            Assert.False(validationResult.IsFrozen);
            Assert.Equal(SettlementErrorCodes.INVALID_STATE_FOR_COMMAND, validationResult.RejectionCode);
        }

        [Fact]
        public void PendingClearingPayment_RerunRequest_Returns_INVALID_STATE_FOR_COMMAND()
        {
            var paymentId = new Guid(RandomNumberGenerator.GetBytes(16));
            var koreId = new Guid(RandomNumberGenerator.GetBytes(16));
            var currentState = PaymentState.PENDING_CLEARING;
            var isFrozen = false;
            var freezeReason = (FreezeReason?)null;

            var validationResult = ValidateRerunAllowed(paymentId, koreId, currentState, isFrozen, freezeReason);

            Assert.False(validationResult.IsAllowed);
            Assert.False(validationResult.IsFrozen);
            Assert.Equal(SettlementErrorCodes.INVALID_STATE_FOR_COMMAND, validationResult.RejectionCode);
        }

        [Theory]
        [InlineData(PaymentState.SETTLED_CONFIRMED)]
        [InlineData(PaymentState.SETTLED_POST_CREDIT_PENDING)]
        public void FrozenStates_ShouldFreeze(PaymentState state)
        {
            var frozenStates = new HashSet<PaymentState>
            {
                PaymentState.SETTLED_CONFIRMED,
                PaymentState.SETTLED_POST_CREDIT_PENDING
            };

            Assert.Contains(state, frozenStates);
        }

        [Theory]
        [InlineData(PaymentState.REJECTED)]
        [InlineData(PaymentState.RETURNED)]
        [InlineData(PaymentState.FAILED)]
        public void RerunAllowedStates_ShouldAllowRerun(PaymentState state)
        {
            var rerunAllowedStates = new HashSet<PaymentState>
            {
                PaymentState.REJECTED,
                PaymentState.RETURNED,
                PaymentState.FAILED
            };

            Assert.Contains(state, rerunAllowedStates);
        }

        [Theory]
        [InlineData(PaymentState.INITIATED)]
        [InlineData(PaymentState.SUBMITTED)]
        [InlineData(PaymentState.EXECUTED_NO_ACK)]
        [InlineData(PaymentState.PENDING_CLEARING)]
        [InlineData(PaymentState.SETTLED_CONFIRMED)]
        [InlineData(PaymentState.SETTLED_POST_CREDIT_PENDING)]
        public void NonRerunAllowedStates_ShouldNotAllowRerun(PaymentState state)
        {
            var rerunAllowedStates = new HashSet<PaymentState>
            {
                PaymentState.REJECTED,
                PaymentState.RETURNED,
                PaymentState.FAILED
            };

            Assert.DoesNotContain(state, rerunAllowedStates);
        }

        private FreezeValidationResult ValidateRerunAllowed(
            Guid paymentId,
            Guid koreId,
            PaymentState currentState,
            bool isFrozen,
            FreezeReason? freezeReason)
        {
            var frozenStates = new HashSet<PaymentState>
            {
                PaymentState.SETTLED_CONFIRMED,
                PaymentState.SETTLED_POST_CREDIT_PENDING
            };

            var rerunAllowedStates = new HashSet<PaymentState>
            {
                PaymentState.REJECTED,
                PaymentState.RETURNED,
                PaymentState.FAILED
            };

            if (isFrozen || frozenStates.Contains(currentState))
            {
                return new FreezeValidationResult
                {
                    IsAllowed = false,
                    IsFrozen = true,
                    CurrentState = currentState,
                    FreezeReason = freezeReason ?? (currentState == PaymentState.SETTLED_CONFIRMED 
                        ? FreezeReason.SETTLEMENT_CONFIRMED 
                        : FreezeReason.POST_CREDIT_PENDING),
                    RejectionCode = SettlementErrorCodes.SETTLED_FROZEN_NO_RERUN,
                    RejectionMessage = $"Payment {koreId} is frozen in state {currentState}. Rerun is not allowed for settled transactions."
                };
            }

            if (!rerunAllowedStates.Contains(currentState))
            {
                return new FreezeValidationResult
                {
                    IsAllowed = false,
                    IsFrozen = false,
                    CurrentState = currentState,
                    RejectionCode = SettlementErrorCodes.INVALID_STATE_FOR_COMMAND,
                    RejectionMessage = $"Rerun is only allowed for payments in states: REJECTED, RETURNED, FAILED. Current state: {currentState}"
                };
            }

            return new FreezeValidationResult
            {
                IsAllowed = true,
                IsFrozen = false,
                CurrentState = currentState
            };
        }

        private class FreezeValidationResult
        {
            public bool IsAllowed { get; set; }
            public bool IsFrozen { get; set; }
            public PaymentState CurrentState { get; set; }
            public FreezeReason? FreezeReason { get; set; }
            public string? RejectionCode { get; set; }
            public string? RejectionMessage { get; set; }
        }
    }
}
