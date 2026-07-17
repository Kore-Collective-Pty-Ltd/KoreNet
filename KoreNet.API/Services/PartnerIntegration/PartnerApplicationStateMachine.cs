using System;
using System.Collections.Generic;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerApplicationStateMachine
    {
        bool CanTransition(string currentStatus, string targetStatus);
        IReadOnlyList<string> GetValidTransitions(string currentStatus);
        IReadOnlyList<string> AllStatuses { get; }
    }

    public class PartnerApplicationStateMachine : IPartnerApplicationStateMachine
    {
        private static readonly Dictionary<string, List<string>> Transitions = new()
        {
            ["draft"] = new List<string> { "submitted" },
            ["submitted"] = new List<string> { "under_review", "rejected" },
            ["under_review"] = new List<string> { "validated", "rejected", "submitted" },
            ["validated"] = new List<string> { "provisioning", "rejected" },
            ["provisioning"] = new List<string> { "activated", "rejected" },
            ["activated"] = new List<string> { "suspended", "deactivated" },
            ["suspended"] = new List<string> { "activated", "deactivated" },
            ["rejected"] = new List<string> { "draft" },
            ["deactivated"] = new List<string>()
        };

        public IReadOnlyList<string> AllStatuses => new List<string>
        {
            "draft", "submitted", "under_review", "validated",
            "provisioning", "activated", "suspended", "rejected", "deactivated"
        };

        public bool CanTransition(string currentStatus, string targetStatus)
        {
            if (Transitions.TryGetValue(currentStatus, out var validTargets))
            {
                return validTargets.Contains(targetStatus);
            }
            return false;
        }

        public IReadOnlyList<string> GetValidTransitions(string currentStatus)
        {
            if (Transitions.TryGetValue(currentStatus, out var validTargets))
            {
                return validTargets.AsReadOnly();
            }
            return Array.Empty<string>();
        }
    }
}
