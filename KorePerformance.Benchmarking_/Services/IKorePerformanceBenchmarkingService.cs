namespace KorePerformance.Benchmarking.Services;

public interface IKorePerformanceBenchmarkingService
{
    Task<StartBenchmarkResultDto> StartBenchmarkSuiteAsync(StartBenchmarkRequestDto request, CancellationToken ct = default);
    Task<BenchmarkStatusDto> GetBenchmarkStatusAsync(string benchmarkId, string correlationId, CancellationToken ct = default);
    Task<BenchmarkResultDto> GetBenchmarkResultsAsync(string benchmarkId, string correlationId, CancellationToken ct = default);
    Task<TpsTestResultDto> RunTpsTestAsync(TpsTestRequestDto request, CancellationToken ct = default);
    Task<LatencyProfileResultDto> ProfileLatencyAsync(LatencyProfileRequestDto request, CancellationToken ct = default);
    Task<LoadSimulationResultDto> RunLoadSimulationAsync(LoadSimulationRequestDto request, CancellationToken ct = default);
    Task<StressTestResultDto> RunStressTestAsync(StressTestRequestDto request, CancellationToken ct = default);
    Task<GenerateReportResultDto> GenerateReportAsync(GenerateReportRequestDto request, CancellationToken ct = default);
    Task<IReadOnlyList<BenchmarkSuiteDto>> ListBenchmarkSuitesAsync(string? category = null, string? correlationId = null, CancellationToken ct = default);
    Task<CompareBenchmarksResultDto> CompareBenchmarksAsync(CompareBenchmarksRequestDto request, CancellationToken ct = default);
    Task<BenchmarkBaselineDto> SetBaselineAsync(SetBaselineRequestDto request, CancellationToken ct = default);
    Task<BenchmarkBaselineDto> GetBaselineAsync(string suiteId, string correlationId, CancellationToken ct = default);
    Task<RegressionResultDto> DetectRegressionAsync(DetectRegressionRequestDto request, CancellationToken ct = default);
}

public record StartBenchmarkRequestDto(string SuiteId, string TargetEnvironment, IDictionary<string, string> Parameters, bool DryRun, string StartedBy, string CorrelationId);
public record StartBenchmarkResultDto(bool Success, string BenchmarkId, string SuiteId, string Status, DateTime StartedAt, string? ErrorMessage);
public record BenchmarkStatusDto(string BenchmarkId, string Status, decimal ProgressPct, int CompletedTests, int TotalTests, DateTime StartedAt, DateTime? CompletedAt);
public record BenchmarkResultDto(string BenchmarkId, string SuiteId, string TargetEnvironment, IReadOnlyList<TestResultDto> TestResults, decimal OverallScore, bool PassedBaseline, DateTime CompletedAt);
public record TestResultDto(string TestName, bool Passed, decimal ActualValue, decimal? BaselineValue, decimal? VariancePct, string Unit, string Status);
public record TpsTestRequestDto(string ServiceId, int TargetTps, int DurationSeconds, int WarmupSeconds, string CorrelationId);
public record TpsTestResultDto(bool Success, string TestId, string ServiceId, int TargetTps, decimal ActualTps, decimal PeakTps, int TotalRequests, int ErrorCount, decimal ErrorRatePct, DateTime CompletedAt);
public record LatencyProfileRequestDto(string ServiceId, string Operation, int SampleCount, int ConcurrentUsers, string CorrelationId);
public record LatencyProfileResultDto(bool Success, string TestId, string ServiceId, decimal P50Ms, decimal P90Ms, decimal P95Ms, decimal P99Ms, decimal P999Ms, decimal MaxMs, decimal MinMs, decimal MeanMs, DateTime CompletedAt);
public record LoadSimulationRequestDto(string ScenarioId, int VirtualUsers, int RampUpSeconds, int SustainSeconds, int RampDownSeconds, string CorrelationId);
public record LoadSimulationResultDto(bool Success, string TestId, int PeakVirtualUsers, decimal PeakTps, decimal AvgResponseMs, decimal ErrorRatePct, IReadOnlyList<LoadPhaseResultDto> PhaseResults, DateTime CompletedAt);
public record LoadPhaseResultDto(string Phase, int VirtualUsers, decimal Tps, decimal ErrorRatePct, decimal AvgResponseMs);
public record StressTestRequestDto(string ServiceId, int StartUsers, int StepUsers, int StepDurationSeconds, int MaxUsers, string CorrelationId);
public record StressTestResultDto(bool Success, string TestId, int BreakingPointUsers, decimal BreakingPointTps, IReadOnlyList<StressStepDto> Steps, DateTime CompletedAt);
public record StressStepDto(int VirtualUsers, decimal Tps, decimal ErrorRatePct, decimal AvgResponseMs, bool BreakingPoint);
public record GenerateReportRequestDto(string BenchmarkId, string ReportFormat, IReadOnlyList<string>? Sections, string GeneratedBy, string CorrelationId);
public record GenerateReportResultDto(bool Success, string ReportId, string ReportUrl, string Format, DateTime GeneratedAt, string? ErrorMessage);
public record BenchmarkSuiteDto(string SuiteId, string Name, string Category, IReadOnlyList<string> Tests, string Version, bool IsActive, DateTime CreatedAt);
public record CompareBenchmarksRequestDto(string BenchmarkAId, string BenchmarkBId, string CorrelationId);
public record CompareBenchmarksResultDto(bool Success, string BenchmarkAId, string BenchmarkBId, IReadOnlyList<MetricComparisonDto> Comparisons, string OverallWinner, string? ErrorMessage);
public record MetricComparisonDto(string MetricName, decimal ValueA, decimal ValueB, decimal VariancePct, string Unit, string Winner);
public record SetBaselineRequestDto(string SuiteId, string BenchmarkId, string SetBy, string CorrelationId);
public record BenchmarkBaselineDto(string SuiteId, string BenchmarkId, IDictionary<string, decimal> BaselineMetrics, string SetBy, DateTime SetAt);
public record DetectRegressionRequestDto(string SuiteId, string BenchmarkId, decimal RegressionThresholdPct, string CorrelationId);
public record RegressionResultDto(bool RegressionDetected, string SuiteId, string BenchmarkId, IReadOnlyList<RegressionDto> Regressions, DateTime AnalyzedAt);
public record RegressionDto(string MetricName, decimal BaselineValue, decimal CurrentValue, decimal VariancePct, string Severity);
