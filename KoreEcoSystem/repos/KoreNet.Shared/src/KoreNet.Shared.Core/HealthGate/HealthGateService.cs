using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Shared.Core.HealthGate;

public sealed class HealthGateService
{
    private readonly IEnumerable<IHealthGateDependency> _dependencies;
    private readonly HealthGateOptions _options;
    private readonly ILogger<HealthGateService> _logger;
    private readonly IReadinessIncidentEmitter _incidentEmitter;

    public HealthGateService(
        IEnumerable<IHealthGateDependency> dependencies,
        IOptions<HealthGateOptions> options,
        ILogger<HealthGateService> logger,
        IReadinessIncidentEmitter incidentEmitter)
    {
        _dependencies = dependencies ?? throw new ArgumentNullException(nameof(dependencies));
        _options = options?.Value ?? throw new ArgumentNullException(nameof(options));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _incidentEmitter = incidentEmitter ?? throw new ArgumentNullException(nameof(incidentEmitter));
    }

    public async Task<HealthGateResult> ExecuteGateChecksAsync(CancellationToken cancellationToken = default)
    {
        var results = new List<HealthGateCheckResult>();
        var allReachable = true;

        foreach (var dependency in _dependencies)
        {
            HealthGateCheckResult? result = null;
            for (var attempt = 0; attempt <= _options.MaxRetries; attempt++)
            {
                try
                {
                    using var cts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
                    cts.CancelAfter(_options.Timeout);
                    result = await dependency.CheckAsync(cts.Token);
                    if (result.IsReachable) break;
                }
                catch (Exception ex)
                {
                    result = new HealthGateCheckResult
                    {
                        DependencyName = dependency.DependencyName,
                        IsReachable = false,
                        ErrorMessage = ex.Message
                    };
                }
                if (attempt < _options.MaxRetries)
                {
                    _logger.LogWarning("HealthGate check failed for {Dependency}, attempt {Attempt}/{MaxRetries}",
                        dependency.DependencyName, attempt + 1, _options.MaxRetries);
                    await Task.Delay(_options.RetryDelay, cancellationToken);
                }
            }
            results.Add(result!);
            if (!result!.IsReachable)
            {
                allReachable = false;
                _logger.LogCritical("HealthGate FAILED for {Dependency}: {Error}",
                    dependency.DependencyName, result.ErrorMessage);
            }
            else
            {
                _logger.LogInformation("HealthGate passed for {Dependency} ({ResponseTime}ms)",
                    dependency.DependencyName, result.ResponseTime.TotalMilliseconds);
            }
        }

        var gateResult = new HealthGateResult
        {
            Passed = allReachable || !_options.FailClosed,
            CheckResults = results,
            CheckedAt = DateTimeOffset.UtcNow
        };

        if (!allReachable && _options.FailClosed)
        {
            _logger.LogCritical("HealthGate FAIL-CLOSED: Service will not start.");
            await _incidentEmitter.EmitReadinessIncidentAsync(gateResult, cancellationToken);
        }
        return gateResult;
    }
}
