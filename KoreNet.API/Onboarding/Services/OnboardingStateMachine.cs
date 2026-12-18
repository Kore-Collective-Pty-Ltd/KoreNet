using System;
using System.Collections.Generic;
using Fabric.Data.Entities.UnifiedOnboarding;

namespace KoreNet.API.Onboarding.Services
{
    public interface IOnboardingStateMachine
    {
        bool CanTransition(OnboardingState from, OnboardingState to);
        IReadOnlyList<OnboardingState> GetAllowedTransitions(OnboardingState current);
        bool IsTerminalState(OnboardingState state);
        bool IsFailureState(OnboardingState state);
    }

    public sealed class OnboardingStateMachine : IOnboardingStateMachine
    {
        private static readonly Dictionary<OnboardingState, HashSet<OnboardingState>> Transitions = new()
        {
            [OnboardingState.DRAFT] = new HashSet<OnboardingState>
            {
                OnboardingState.SUBMITTED
            },
            [OnboardingState.SUBMITTED] = new HashSet<OnboardingState>
            {
                OnboardingState.VALIDATING,
                OnboardingState.REJECTED
            },
            [OnboardingState.VALIDATING] = new HashSet<OnboardingState>
            {
                OnboardingState.UNDER_REVIEW,
                OnboardingState.REJECTED,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.UNDER_REVIEW] = new HashSet<OnboardingState>
            {
                OnboardingState.NEGOTIATING,
                OnboardingState.APPROVED,
                OnboardingState.REJECTED,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.NEGOTIATING] = new HashSet<OnboardingState>
            {
                OnboardingState.APPROVED,
                OnboardingState.UNDER_REVIEW,
                OnboardingState.REJECTED,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.APPROVED] = new HashSet<OnboardingState>
            {
                OnboardingState.PROVISIONING,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.PROVISIONING] = new HashSet<OnboardingState>
            {
                OnboardingState.INTEGRATING,
                OnboardingState.ROLLED_BACK,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.INTEGRATING] = new HashSet<OnboardingState>
            {
                OnboardingState.VERIFYING,
                OnboardingState.ROLLED_BACK,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.VERIFYING] = new HashSet<OnboardingState>
            {
                OnboardingState.ACTIVATED,
                OnboardingState.ROLLED_BACK,
                OnboardingState.ON_HOLD
            },
            [OnboardingState.ON_HOLD] = new HashSet<OnboardingState>
            {
                OnboardingState.SUBMITTED,
                OnboardingState.VALIDATING,
                OnboardingState.UNDER_REVIEW,
                OnboardingState.NEGOTIATING,
                OnboardingState.APPROVED,
                OnboardingState.PROVISIONING,
                OnboardingState.REJECTED,
                OnboardingState.ROLLED_BACK
            },
            [OnboardingState.ACTIVATED] = new HashSet<OnboardingState>(),
            [OnboardingState.REJECTED] = new HashSet<OnboardingState>(),
            [OnboardingState.ROLLED_BACK] = new HashSet<OnboardingState>()
        };

        public bool CanTransition(OnboardingState from, OnboardingState to)
        {
            return Transitions.TryGetValue(from, out var allowed) && allowed.Contains(to);
        }

        public IReadOnlyList<OnboardingState> GetAllowedTransitions(OnboardingState current)
        {
            if (Transitions.TryGetValue(current, out var allowed))
                return new List<OnboardingState>(allowed);
            return Array.Empty<OnboardingState>();
        }

        public bool IsTerminalState(OnboardingState state)
        {
            return state == OnboardingState.ACTIVATED
                || state == OnboardingState.REJECTED
                || state == OnboardingState.ROLLED_BACK;
        }

        public bool IsFailureState(OnboardingState state)
        {
            return state == OnboardingState.REJECTED
                || state == OnboardingState.ON_HOLD
                || state == OnboardingState.ROLLED_BACK;
        }
    }
}
