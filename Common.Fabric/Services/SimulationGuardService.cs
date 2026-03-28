using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Simulation Guard Service - PRODUCTION ENFORCEMENT AT STARTUP
    /// Version: 77777.7.7 - Genesis Celestial Quantum State
    /// 
    /// This service validates at application startup that NO simulation, mock, stub,
    /// dry-run, or fake configurations are enabled. If any are detected, the application
    /// will FAIL TO START with a clear error message.
    /// 
    /// BLOCKED CONFIGURATIONS:
    /// - SimulationMode, MockMode, DryRunMode, TestMode, SandboxMode
    /// - Any configuration key containing "simulate", "mock", "stub", "fake", "dryrun"
    /// - Environment variables indicating non-production mode
    /// 
    /// This guard ensures KoreNet CANNOT be started in any simulation mode.
    /// </summary>
    public interface ISimulationGuardService
    {
        /// <summary>
        /// Validates that no simulation configurations are enabled.
        /// Throws InvalidOperationException if any simulation mode is detected.
        /// </summary>
        void ValidateProductionMode();

        /// <summary>
        /// Gets the list of blocked configuration patterns.
        /// </summary>
        IReadOnlyList<string> GetBlockedPatterns();
    }

    public class SimulationGuardService : ISimulationGuardService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<SimulationGuardService> _logger;
        private readonly IHostEnvironment _environment;

        // Configuration keys that indicate simulation mode - ALL BLOCKED
        private static readonly HashSet<string> BlockedConfigKeys = new(StringComparer.OrdinalIgnoreCase)
        {
            "SimulationMode",
            "Simulation:Enabled",
            "Simulation:Mode",
            "MockMode",
            "Mock:Enabled",
            "Mock:Mode",
            "DryRunMode",
            "DryRun:Enabled",
            "DryRun:Mode",
            "TestMode",
            "Test:Enabled",
            "Test:Mode",
            "SandboxMode",
            "Sandbox:Enabled",
            "Sandbox:Mode",
            "FakeMode",
            "Fake:Enabled",
            "Fake:Mode",
            "StubMode",
            "Stub:Enabled",
            "Stub:Mode",
            "PreviewMode",
            "Preview:Enabled",
            "Preview:Mode",
            "DemoMode",
            "Demo:Enabled",
            "Demo:Mode",
            "DebugSimulation",
            "Debug:Simulation",
            "BypassProduction",
            "Bypass:Production",
            "SkipValidation",
            "Skip:Validation",
            "ForceSuccess",
            "Force:Success",
            "NoExecute",
            "No:Execute",
            "SkipExecution",
            "Skip:Execution",
            "Blockchain:SimulationMode",
            "Blockchain:MockMode",
            "Blockchain:DryRun",
            "Payment:SimulationMode",
            "Payment:MockMode",
            "Payment:DryRun",
            "Settlement:SimulationMode",
            "Settlement:MockMode",
            "Settlement:DryRun",
            "Banking:SimulationMode",
            "Banking:MockMode",
            "Banking:DryRun",
            "Transfer:SimulationMode",
            "Transfer:MockMode",
            "Transfer:DryRun",
            "Transaction:SimulationMode",
            "Transaction:MockMode",
            "Transaction:DryRun"
        };

        // Environment variables that indicate simulation mode - ALL BLOCKED
        private static readonly HashSet<string> BlockedEnvVars = new(StringComparer.OrdinalIgnoreCase)
        {
            "SIMULATION_MODE",
            "MOCK_MODE",
            "DRY_RUN_MODE",
            "DRYRUN_MODE",
            "TEST_MODE",
            "SANDBOX_MODE",
            "FAKE_MODE",
            "STUB_MODE",
            "PREVIEW_MODE",
            "DEMO_MODE",
            "DEBUG_SIMULATION",
            "BYPASS_PRODUCTION",
            "SKIP_VALIDATION",
            "FORCE_SUCCESS",
            "NO_EXECUTE",
            "SKIP_EXECUTION",
            "BLOCKCHAIN_SIMULATION",
            "BLOCKCHAIN_MOCK",
            "BLOCKCHAIN_DRYRUN",
            "PAYMENT_SIMULATION",
            "PAYMENT_MOCK",
            "PAYMENT_DRYRUN",
            "KORENET_SIMULATION",
            "KORENET_MOCK",
            "KORENET_DRYRUN",
            "KORENET_TEST_MODE"
        };

        // Regex patterns for detecting simulation in configuration values
        private static readonly Regex SimulationValuePattern = new(
            @"^(true|1|yes|on|enabled|simulate|mock|fake|stub|test|sandbox|demo|preview|dryrun|dry-run|dry_run)$",
            RegexOptions.IgnoreCase | RegexOptions.Compiled);

        public SimulationGuardService(
            IConfiguration configuration,
            ILogger<SimulationGuardService> logger,
            IHostEnvironment environment)
        {
            _configuration = configuration;
            _logger = logger;
            _environment = environment;
        }

        public void ValidateProductionMode()
        {
            _logger.LogInformation("SimulationGuard: Validating production mode configuration...");

            var violations = new List<string>();

            // Check blocked configuration keys
            foreach (var key in BlockedConfigKeys)
            {
                var value = _configuration[key];
                if (!string.IsNullOrEmpty(value) && IsSimulationValue(value))
                {
                    violations.Add($"Configuration '{key}' = '{value}' indicates simulation mode");
                }
            }

            // Check blocked environment variables
            foreach (var envVar in BlockedEnvVars)
            {
                var value = Environment.GetEnvironmentVariable(envVar);
                if (!string.IsNullOrEmpty(value) && IsSimulationValue(value))
                {
                    violations.Add($"Environment variable '{envVar}' = '{value}' indicates simulation mode");
                }
            }

            // Scan all configuration for simulation-related keys
            var allConfigKeys = GetAllConfigurationKeys();
            foreach (var key in allConfigKeys)
            {
                if (ContainsSimulationKeyword(key))
                {
                    var value = _configuration[key];
                    if (!string.IsNullOrEmpty(value) && IsSimulationValue(value))
                    {
                        violations.Add($"Configuration '{key}' = '{value}' contains simulation keyword");
                    }
                }
            }

            // Check ASPNETCORE_ENVIRONMENT for non-production indicators
            var aspNetEnv = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT");
            if (!string.IsNullOrEmpty(aspNetEnv))
            {
                var lowerEnv = aspNetEnv.ToLowerInvariant();
                if (lowerEnv.Contains("simulation") || lowerEnv.Contains("mock") || 
                    lowerEnv.Contains("fake") || lowerEnv.Contains("stub") ||
                    lowerEnv.Contains("sandbox") || lowerEnv.Contains("demo"))
                {
                    violations.Add($"ASPNETCORE_ENVIRONMENT '{aspNetEnv}' indicates simulation mode");
                }
            }

            // Check DOTNET_ENVIRONMENT for non-production indicators
            var dotnetEnv = Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT");
            if (!string.IsNullOrEmpty(dotnetEnv))
            {
                var lowerEnv = dotnetEnv.ToLowerInvariant();
                if (lowerEnv.Contains("simulation") || lowerEnv.Contains("mock") || 
                    lowerEnv.Contains("fake") || lowerEnv.Contains("stub") ||
                    lowerEnv.Contains("sandbox") || lowerEnv.Contains("demo"))
                {
                    violations.Add($"DOTNET_ENVIRONMENT '{dotnetEnv}' indicates simulation mode");
                }
            }

            if (violations.Count > 0)
            {
                var errorMessage = $"SIMULATION GUARD VIOLATION: KoreNet cannot start in simulation mode.\n" +
                    $"Detected {violations.Count} violation(s):\n" +
                    string.Join("\n", violations.Select((v, i) => $"  {i + 1}. {v}")) +
                    "\n\nKoreNet operates in PRODUCTION MODE ONLY. " +
                    "All simulation, mock, stub, dry-run, and fake configurations must be removed or disabled.";

                _logger.LogCritical("SIMULATION GUARD STARTUP FAILURE: {Violations}", string.Join("; ", violations));

                throw new InvalidOperationException(errorMessage);
            }

            _logger.LogInformation(
                "SimulationGuard: Production mode validated successfully. No simulation configurations detected.");
        }

        public IReadOnlyList<string> GetBlockedPatterns()
        {
            var patterns = new List<string>();
            patterns.AddRange(BlockedConfigKeys);
            patterns.AddRange(BlockedEnvVars);
            return patterns.AsReadOnly();
        }

        private bool IsSimulationValue(string value)
        {
            return SimulationValuePattern.IsMatch(value.Trim());
        }

        private bool ContainsSimulationKeyword(string key)
        {
            var lowerKey = key.ToLowerInvariant();
            return lowerKey.Contains("simulat") ||
                   lowerKey.Contains("mock") ||
                   lowerKey.Contains("fake") ||
                   lowerKey.Contains("stub") ||
                   lowerKey.Contains("dryrun") ||
                   lowerKey.Contains("dry_run") ||
                   lowerKey.Contains("dry-run") ||
                   lowerKey.Contains("sandbox") ||
                   lowerKey.Contains("demo") ||
                   lowerKey.Contains("preview") ||
                   lowerKey.Contains("noexecute") ||
                   lowerKey.Contains("no_execute") ||
                   lowerKey.Contains("skipexec") ||
                   lowerKey.Contains("skip_exec");
        }

        private const int MaxKeyDepth = 5;
        private const int MaxTotalKeys = 500;

        private IEnumerable<string> GetAllConfigurationKeys()
        {
            var keys = new HashSet<string>();
            
            try
            {
                if (_configuration is IConfigurationRoot root)
                {
                    foreach (var provider in root.Providers)
                    {
                        GetProviderKeys(provider, null, keys, 0);
                        if (keys.Count >= MaxTotalKeys) break;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "SimulationGuard: Could not enumerate all configuration keys");
            }

            return keys;
        }

        private void GetProviderKeys(IConfigurationProvider provider, string? parentPath, HashSet<string> keys, int depth)
        {
            if (depth >= MaxKeyDepth || keys.Count >= MaxTotalKeys) return;

            try
            {
                var childKeys = provider.GetChildKeys(Enumerable.Empty<string>(), parentPath);
                foreach (var key in childKeys)
                {
                    if (keys.Count >= MaxTotalKeys) return;
                    var fullKey = parentPath == null ? key : $"{parentPath}:{key}";
                    if (!keys.Add(fullKey)) continue;
                    GetProviderKeys(provider, fullKey, keys, depth + 1);
                }
            }
            catch
            {
            }
        }
    }

    /// <summary>
    /// Extension methods for registering Simulation Guard services
    /// </summary>
    public static class SimulationGuardServiceExtensions
    {
        /// <summary>
        /// Adds Simulation Guard service to the service collection.
        /// </summary>
        public static IServiceCollection AddSimulationGuard(this IServiceCollection services)
        {
            services.AddSingleton<ISimulationGuardService, SimulationGuardService>();
            return services;
        }

        /// <summary>
        /// Validates production mode at startup. Call this in Program.cs after building the host.
        /// Throws InvalidOperationException if any simulation mode is detected.
        /// </summary>
        public static IHost ValidateProductionMode(this IHost host)
        {
            var guard = host.Services.GetRequiredService<ISimulationGuardService>();
            guard.ValidateProductionMode();
            return host;
        }

    }
}
