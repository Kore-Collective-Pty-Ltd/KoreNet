using System;
using System.Collections.Generic;

namespace KoreNet.API.Services.BankOnboarding
{
    public static class BankApplicationStateMachine
    {
        public const string Draft = "draft";
        public const string Submitted = "submitted";
        public const string UnderReview = "under_review";
        public const string Validated = "validated";
        public const string Provisioning = "provisioning";
        public const string Activated = "activated";
        public const string Rejected = "rejected";

        private static readonly Dictionary<string, HashSet<string>> ValidTransitions = new()
        {
            [Draft] = new HashSet<string> { Submitted },
            [Submitted] = new HashSet<string> { UnderReview, Rejected },
            [UnderReview] = new HashSet<string> { Validated, Rejected },
            [Validated] = new HashSet<string> { Provisioning, Rejected },
            [Provisioning] = new HashSet<string> { Activated, Rejected },
            [Activated] = new HashSet<string>(),
            [Rejected] = new HashSet<string> { Draft }
        };

        public static bool CanTransition(string fromStatus, string toStatus)
        {
            if (!ValidTransitions.TryGetValue(fromStatus, out var allowedTargets))
                return false;
            return allowedTargets.Contains(toStatus);
        }

        public static void ValidateTransition(string fromStatus, string toStatus)
        {
            if (!CanTransition(fromStatus, toStatus))
                throw new InvalidOperationException(
                    $"Invalid state transition from '{fromStatus}' to '{toStatus}'");
        }

        public static string[] GetAllowedTransitions(string currentStatus)
        {
            if (!ValidTransitions.TryGetValue(currentStatus, out var allowedTargets))
                return Array.Empty<string>();
            var result = new string[allowedTargets.Count];
            allowedTargets.CopyTo(result);
            return result;
        }

        public static bool IsTerminalState(string status)
        {
            return status == Activated;
        }

        public static bool IsValidStatus(string status)
        {
            return ValidTransitions.ContainsKey(status);
        }
    }
}
