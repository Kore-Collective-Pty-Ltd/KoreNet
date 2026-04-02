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
        public string ValidationId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class EnhancementResult
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public Dictionary<string, object> Data { get; set; }
        public int TotalEnhancements { get; set; }
        public List<string> AppliedFeatures { get; set; } = new();
        public List<string> AppliedEnhancements { get; set; } = new();
        public TimeSpan Duration { get; set; }
        public string Error { get; set; } = string.Empty;
        public string EnhancementId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class ComplianceValidationResult
    {
        public bool IsCompliant { get; set; }
        public List<string> Issues { get; set; }
        public string ValidationId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public List<ComplianceCheck> Checks { get; set; } = new();
        public string TransactionId { get; set; } = string.Empty;
        public Dictionary<string, object> JurisdictionResults { get; set; } = new();
        public double ComplianceScore { get; set; }
    }

    public class ComplianceCheck
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class HealthCheckResult
    {
        public string Status { get; set; }
        public Dictionary<string, object> Details { get; set; }
        public string MigrationId { get; set; } = string.Empty;
        public string OverallStatus { get; set; } = string.Empty;
        public List<HealthCheck> Checks { get; set; } = new();
        public DateTime CheckedAt { get; set; }
    }

    public class HealthCheck
    {
        public string Name { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public int ResponseTimeMs { get; set; }
    }

    public class MonitoringMetrics
    {
        public Dictionary<string, double> Metrics { get; set; }
        public DateTime Timestamp { get; set; }
        public string MigrationId { get; set; } = string.Empty;
        public double ProgressPercentage { get; set; }
        public double CpuUsagePercent { get; set; }
        public double MemoryUsageMB { get; set; }
        public double NetworkLatencyMs { get; set; }
        public int DatabaseConnectionsActive { get; set; }
        public double CacheHitRate { get; set; }
        public int ActiveRequests { get; set; }
        public double AverageResponseTimeMs { get; set; }
        public double ErrorRate { get; set; }
        public DateTime CollectedAt { get; set; }
    }

    public class TransactionParticipant
    {
        public string Id { get; set; }
        public string Name { get; set; }
        public string Role { get; set; }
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
