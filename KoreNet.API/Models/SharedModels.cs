namespace KoreNet.API.Models
{
    public class WorkflowDefinition
    {
        public string Id { get; set; }
        public string Name { get; set; }
        public List<WorkflowStepDefinition> Steps { get; set; }
    }

    public class WorkflowStepDefinition
    {
        public string Id { get; set; }
        public string Name { get; set; }
        public string Action { get; set; }
    }

    public class WorkflowStep
    {
        public string Id { get; set; }
        public string Name { get; set; }
        public string Status { get; set; }
    }

    public class WorkflowExecution
    {
        public string Id { get; set; }
        public string WorkflowId { get; set; }
        public string Status { get; set; }
        public DateTime StartTime { get; set; }
    }

    public class WorkflowStepResult
    {
        public string StepId { get; set; }
        public bool Success { get; set; }
        public string Message { get; set; }
    }

    public class WorkflowStatus
    {
        public string Status { get; set; }
        public string Message { get; set; }
    }

    public class ValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Errors { get; set; }
    }

    public class EnhancementResult
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public Dictionary<string, object> Data { get; set; }
    }

    public class ComplianceValidationResult
    {
        public bool IsCompliant { get; set; }
        public List<string> Issues { get; set; }
    }

    public class HealthCheckResult
    {
        public string Status { get; set; }
        public Dictionary<string, object> Details { get; set; }
    }

    public class MonitoringMetrics
    {
        public Dictionary<string, double> Metrics { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class TransactionParticipant
    {
        public string Id { get; set; }
        public string Name { get; set; }
        public string Role { get; set; }
    }
}

    public class WorldExpertResult
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public string AnalysisType { get; set; }
        public List<string> Insights { get; set; }
        public Dictionary<string, object> Recommendations { get; set; }
        public Dictionary<string, object> Data { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class EnterpriseFeatureResult
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public string FeatureType { get; set; }
        public List<string> AppliedFeatures { get; set; }
        public Dictionary<string, object> Metrics { get; set; }
        public Dictionary<string, object> Configuration { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
