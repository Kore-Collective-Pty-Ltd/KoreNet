using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class ReleaseWorkflowRequest
    {
        public string Type { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string TargetId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public List<string>? PreserveEscrow { get; set; }
        public bool GenerateDocumentation { get; set; } = true;
        public bool IncludeDigitalNotarization { get; set; } = true;
    }

    public class ReleaseWorkflowResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public List<ReleaseWorkflowStep> Steps { get; set; } = new List<ReleaseWorkflowStep>();
        public List<string> DocumentsGenerated { get; set; } = new List<string>();
        public string? UllBroadcastHash { get; set; }
        public List<string> Errors { get; set; } = new List<string>();
    }

    public class ReleaseWorkflowStep
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? Details { get; set; }
    }
}
