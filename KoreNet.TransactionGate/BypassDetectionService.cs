using System.Reflection;
using Microsoft.Extensions.Logging;

namespace KoreNet.TransactionGate;

/// <summary>
/// Scans the codebase at runtime for potential governance bypass paths.
/// Detects methods that move funds, change ledger state, dispatch settlements,
/// or release vaults without governance evaluation or release revalidation.
/// </summary>
public sealed class BypassDetectionService
{
    private readonly ILogger<BypassDetectionService> _logger;

    /// <summary>Method name patterns that indicate money-moving operations.</summary>
    private static readonly string[] MoneyMovingPatterns =
    {
        "TransferAsync", "SendPayment", "ExecuteSettlement", "PostLedgerEntry",
        "DispatchFunds", "MoveLiquidity", "ReleaseVaultFunds", "DispatchAsync",
        "SettleAsync", "BroadcastTransaction", "CommitSettlement", "ReleaseAsync",
        "FinalizeLedger", "ExecuteReleaseAsync", "ProcessSettlementAsync",
        "ReserveFundsAsync", "ReleaseFundsAsync", "AllocateFundsAsync",
        "ExecuteTreasuryOperationAsync", "ExecuteMultiVaultTransferAsync",
        "ExecuteE2EPaymentAsync", "ProcessBlockchainSettlementAsync",
        "ExecuteSwiftSettlementAsync", "ExecuteFedwireSettlementAsync",
        "ExecuteSepaSettlementAsync", "ManageLiquidityPoolsAsync",
        "ExecuteEscrowSettlementAsync", "ProcessReserveOperationAsync"
    };

    /// <summary>Type names that indicate governance-aware services.</summary>
    private static readonly string[] GovernanceAwareTypes =
    {
        "GovernanceEnforcementMiddleware", "ITransactionGovernanceEngine",
        "ISettlementReleaseGate", "CompositeGovernanceEngine",
        "SettlementReleaseGate", "GovernanceRejectionException"
    };

    public BypassDetectionService(ILogger<BypassDetectionService> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// Scans loaded assemblies for potential governance bypass paths.
    /// Returns a list of detected bypass findings.
    /// </summary>
    public List<BypassFinding> ScanForBypasses(IEnumerable<Assembly>? assemblies = null)
    {
        var findings = new List<BypassFinding>();
        var targetAssemblies = assemblies ?? AppDomain.CurrentDomain.GetAssemblies()
            .Where(a => a.FullName?.StartsWith("KoreNet") == true ||
                        a.FullName?.StartsWith("KoreOrchestrator") == true ||
                        a.FullName?.StartsWith("KoreSettlement") == true ||
                        a.FullName?.StartsWith("KoreVault") == true ||
                        a.FullName?.StartsWith("Treasury") == true ||
                        a.FullName?.StartsWith("Stablecoin") == true);

        foreach (var assembly in targetAssemblies)
        {
            try
            {
                ScanAssembly(assembly, findings);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to scan assembly {Assembly} for bypass paths", assembly.FullName);
            }
        }

        _logger.LogInformation("Bypass detection scan complete: {FindingCount} potential bypasses found", findings.Count);
        return findings;
    }

    private void ScanAssembly(Assembly assembly, List<BypassFinding> findings)
    {
        foreach (var type in assembly.GetTypes().Where(t => t.IsClass && !t.IsAbstract))
        {
            // Check if type has governance dependencies
            var hasGovernanceDependency = HasGovernanceDependency(type);

            foreach (var method in type.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly))
            {
                if (!IsMoneyMovingMethod(method.Name)) continue;

                if (!hasGovernanceDependency)
                {
                    findings.Add(new BypassFinding
                    {
                        AssemblyName = assembly.GetName().Name ?? "Unknown",
                        TypeName = type.FullName ?? type.Name,
                        MethodName = method.Name,
                        Severity = BypassSeverity.High,
                        Description = $"Money-moving method '{method.Name}' found in type '{type.Name}' " +
                                      "which does not inject any governance services (ITransactionGovernanceEngine, " +
                                      "ISettlementReleaseGate, GovernanceEnforcementMiddleware).",
                        Remediation = "Inject GovernanceEnforcementMiddleware and call EnforceGovernanceAsync " +
                                      "before executing the money-moving operation."
                    });
                }
            }
        }
    }

    private static bool IsMoneyMovingMethod(string methodName)
    {
        return MoneyMovingPatterns.Any(pattern =>
            methodName.Contains(pattern, StringComparison.OrdinalIgnoreCase));
    }

    private static bool HasGovernanceDependency(Type type)
    {
        // Check constructor parameters for governance types
        var constructors = type.GetConstructors();
        foreach (var ctor in constructors)
        {
            var parameters = ctor.GetParameters();
            foreach (var param in parameters)
            {
                var paramTypeName = param.ParameterType.Name;
                if (GovernanceAwareTypes.Any(g =>
                    paramTypeName.Contains(g, StringComparison.OrdinalIgnoreCase)))
                {
                    return true;
                }
            }
        }

        // Check fields and properties for governance types
        var fields = type.GetFields(BindingFlags.NonPublic | BindingFlags.Instance);
        foreach (var field in fields)
        {
            var fieldTypeName = field.FieldType.Name;
            if (GovernanceAwareTypes.Any(g =>
                fieldTypeName.Contains(g, StringComparison.OrdinalIgnoreCase)))
            {
                return true;
            }
        }

        return false;
    }
}

/// <summary>A detected potential governance bypass.</summary>
public sealed class BypassFinding
{
    public string AssemblyName { get; set; } = string.Empty;
    public string TypeName { get; set; } = string.Empty;
    public string MethodName { get; set; } = string.Empty;
    public BypassSeverity Severity { get; set; }
    public string Description { get; set; } = string.Empty;
    public string Remediation { get; set; } = string.Empty;
    public DateTimeOffset DetectedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>Severity of a governance bypass finding.</summary>
public enum BypassSeverity
{
    Info = 0,
    Low = 1,
    Medium = 2,
    High = 3,
    Critical = 4
}
