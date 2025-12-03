using System;
using System.Collections.Generic;

namespace KoreNet.JPM.SimulatorMultiverse.Models
{
    public enum SimulationStatus
    {
        Created,
        Queued,
        Running,
        Paused,
        Completed,
        Failed,
        Cancelled
    }

    public enum SimulationType
    {
        SinglePayment,
        BatchPayment,
        LoadTest,
        StressTest,
        FailureScenario,
        ComplianceTest,
        EndToEnd
    }

    public enum SandboxStatus
    {
        Created,
        Active,
        Inactive,
        Expired,
        Deleted
    }

    public enum SandboxEnvironment
    {
        Development,
        Testing,
        Staging,
        UAT
    }

    public enum ScenarioType
    {
        HappyPath,
        FailureRecovery,
        Timeout,
        PartialFailure,
        ComplianceRejection,
        HighVolume,
        LowLatency
    }

    public class Simulation
    {
        public string SimulationId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public string SandboxId { get; set; } = string.Empty;
        public SimulationType SimulationType { get; set; }
        public SimulationConfiguration Configuration { get; set; } = new();
        public SimulationStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public DateTime? CancelledAt { get; set; }
        public string? ErrorMessage { get; set; }
        public List<SimulationStepResult>? Results { get; set; }
        public SimulationSummaryData? Summary { get; set; }
    }

    public class SimulationConfiguration
    {
        public int? PaymentCount { get; set; } = 10;
        public List<string>? PaymentRails { get; set; }
        public string? Currency { get; set; } = "USD";
        public AmountRange? AmountRange { get; set; }
        public TimeSpan? DelayBetweenPayments { get; set; }
        public double? FailureRate { get; set; } = 0.05;
        public bool? EnableCompliance { get; set; } = true;
        public bool? EnableAuditLogging { get; set; } = true;
        public int? ConcurrentPayments { get; set; } = 1;
        public TimeSpan? Timeout { get; set; }
    }

    public class AmountRange
    {
        public decimal Min { get; set; } = 1000m;
        public decimal Max { get; set; } = 1000000m;
    }

    public class SimulationStepResult
    {
        public int StepIndex { get; set; }
        public bool Success { get; set; }
        public string PaymentRail { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public TimeSpan Latency { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object>? Details { get; set; }
    }

    public class SimulationSummaryData
    {
        public int TotalPayments { get; set; }
        public int SuccessfulPayments { get; set; }
        public int FailedPayments { get; set; }
        public decimal SuccessRate { get; set; }
        public decimal TotalVolume { get; set; }
        public TimeSpan AverageLatency { get; set; }
    }

    public class SimulationRequest
    {
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public string SandboxId { get; set; } = string.Empty;
        public SimulationType SimulationType { get; set; }
        public SimulationConfiguration? Configuration { get; set; }
        public string? CreatedBy { get; set; }
    }

    public class SimulationResult
    {
        public bool Success { get; set; }
        public string SimulationId { get; set; } = string.Empty;
        public Simulation? Simulation { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SimulationSummary
    {
        public string SimulationId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public SimulationStatus Status { get; set; }
        public SimulationType SimulationType { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class SimulationMetrics
    {
        public string SimulationId { get; set; } = string.Empty;
        public int TotalSteps { get; set; }
        public int SuccessfulSteps { get; set; }
        public int FailedSteps { get; set; }
        public TimeSpan AverageLatency { get; set; }
        public TimeSpan MinLatency { get; set; }
        public TimeSpan MaxLatency { get; set; }
        public decimal TotalVolume { get; set; }
        public decimal ThroughputPerSecond { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class SimulationMetricsResult
    {
        public bool Success { get; set; }
        public string SimulationId { get; set; } = string.Empty;
        public SimulationMetrics? Metrics { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class Sandbox
    {
        public string SandboxId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public SandboxEnvironment Environment { get; set; }
        public SandboxConfiguration Configuration { get; set; } = new();
        public SandboxStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime? ActivatedAt { get; set; }
        public DateTime? DeactivatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public int? ResetCount { get; set; }
        public DateTime? LastResetAt { get; set; }
    }

    public class SandboxConfiguration
    {
        public List<string> EnabledPaymentRails { get; set; } = new();
        public string DefaultCurrency { get; set; } = "USD";
        public decimal MaxTransactionAmount { get; set; } = 100000000m;
        public bool EnableCompliance { get; set; } = true;
        public bool EnableAuditLogging { get; set; } = true;
        public Dictionary<string, object>? CustomSettings { get; set; }
    }

    public class SandboxRequest
    {
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public SandboxEnvironment? Environment { get; set; }
        public SandboxConfiguration? Configuration { get; set; }
        public string? CreatedBy { get; set; }
        public DateTime? ExpiresAt { get; set; }
    }

    public class SandboxResult
    {
        public bool Success { get; set; }
        public string SandboxId { get; set; } = string.Empty;
        public Sandbox? Sandbox { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SandboxSummary
    {
        public string SandboxId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public SandboxEnvironment Environment { get; set; }
        public SandboxStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    public class SandboxAccount
    {
        public string AccountId { get; set; } = string.Empty;
        public string SandboxId { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal Balance { get; set; }
        public string BIC { get; set; } = string.Empty;
        public string IBAN { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class SandboxAccountRequest
    {
        public string AccountName { get; set; } = string.Empty;
        public string AccountType { get; set; } = "CHECKING";
        public string? Currency { get; set; }
        public decimal? InitialBalance { get; set; }
        public string? BIC { get; set; }
        public string? IBAN { get; set; }
    }

    public class SandboxAccountResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public SandboxAccount? Account { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class Scenario
    {
        public string ScenarioId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public ScenarioType ScenarioType { get; set; }
        public List<ScenarioStep> Steps { get; set; } = new();
        public Dictionary<string, object>? Parameters { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public class ScenarioStep
    {
        public int StepNumber { get; set; }
        public string Action { get; set; } = string.Empty;
        public Dictionary<string, object>? Parameters { get; set; }
        public string? ExpectedResult { get; set; }
        public TimeSpan? Delay { get; set; }
    }

    public class ScenarioRequest
    {
        public string Name { get; set; } = string.Empty;
        public string? Description { get; set; }
        public ScenarioType ScenarioType { get; set; }
        public List<ScenarioStep>? Steps { get; set; }
        public Dictionary<string, object>? Parameters { get; set; }
    }

    public class ScenarioResult
    {
        public bool Success { get; set; }
        public string ScenarioId { get; set; } = string.Empty;
        public Scenario? Scenario { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ScenarioExecutionResult
    {
        public bool Success { get; set; }
        public string ExecutionId { get; set; } = string.Empty;
        public string ScenarioId { get; set; } = string.Empty;
        public List<ScenarioStepResult>? StepResults { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ScenarioStepResult
    {
        public int StepNumber { get; set; }
        public bool Success { get; set; }
        public string? ActualResult { get; set; }
        public TimeSpan Duration { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class LoadTestRequest
    {
        public string SandboxId { get; set; } = string.Empty;
        public int ConcurrentUsers { get; set; } = 10;
        public int RequestsPerUser { get; set; } = 100;
        public TimeSpan Duration { get; set; } = TimeSpan.FromMinutes(5);
        public TimeSpan RampUpTime { get; set; } = TimeSpan.FromSeconds(30);
        public string PaymentRail { get; set; } = "SWIFT";
    }

    public class LoadTestResult
    {
        public bool Success { get; set; }
        public string LoadTestId { get; set; } = string.Empty;
        public int TotalRequests { get; set; }
        public int SuccessfulRequests { get; set; }
        public int FailedRequests { get; set; }
        public decimal RequestsPerSecond { get; set; }
        public TimeSpan AverageLatency { get; set; }
        public TimeSpan P50Latency { get; set; }
        public TimeSpan P95Latency { get; set; }
        public TimeSpan P99Latency { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
