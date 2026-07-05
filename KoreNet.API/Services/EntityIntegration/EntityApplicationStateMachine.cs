using System;
using System.Collections.Generic;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntityApplicationStateMachine
    {
        bool CanTransition(string currentStatus, string targetStatus);
        IReadOnlyList<string> GetValidTransitions(string currentStatus);
        IReadOnlyList<string> AllStatuses { get; }
    }

    public class EntityApplicationStateMachine : IEntityApplicationStateMachine
    {
        private static readonly Dictionary<string, List<string>> Transitions = new()
        {
            ["draft"] = new List<string> { "submitted" },
            ["submitted"] = new List<string> { "review", "rejected" },
            ["review"] = new List<string> { "validated", "rejected", "submitted" },
            ["validated"] = new List<string> { "provisioning", "rejected" },
            ["provisioning"] = new List<string> { "active", "rejected" },
            ["active"] = new List<string> { "suspended", "deactivated" },
            ["suspended"] = new List<string> { "active", "deactivated" },
            ["rejected"] = new List<string> { "draft" },
            ["deactivated"] = new List<string>()
        };

        public IReadOnlyList<string> AllStatuses => new List<string>
        {
            "draft", "submitted", "review", "validated",
            "provisioning", "active", "suspended", "rejected", "deactivated"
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
