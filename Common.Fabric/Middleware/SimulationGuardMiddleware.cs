using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Middleware
{
    /// <summary>
    /// Simulation Guard Middleware - PRODUCTION ENFORCEMENT
    /// Version: 77777.7.7 - Genesis Celestial Quantum State
    /// 
    /// This middleware BLOCKS all simulation, mock, stub, dry-run, and fake operations
    /// in production environments. Any attempt to use simulation mode will be rejected
    /// with a 403 Forbidden response.
    /// 
    /// BLOCKED PATTERNS:
    /// - Simulation mode headers (X-Simulation-Mode, X-Mock-Mode, X-DryRun, etc.)
    /// - Simulation query parameters (?simulate=true, ?dryRun=true, ?mock=true, etc.)
    /// - Simulation request body patterns (detected via content inspection)
    /// - Test/sandbox environment indicators
    /// 
    /// This guard ensures that KoreNet operates ONLY in production mode with real
    /// blockchain transactions, real banking APIs, and real payment processing.
    /// </summary>
    public class SimulationGuardMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<SimulationGuardMiddleware> _logger;

        // Headers that indicate simulation/mock/test mode - ALL BLOCKED
        private static readonly HashSet<string> BlockedHeaders = new(StringComparer.OrdinalIgnoreCase)
        {
            "X-Simulation-Mode",
            "X-Simulate",
            "X-Mock-Mode",
            "X-Mock",
            "X-DryRun",
            "X-Dry-Run",
            "X-Test-Mode",
            "X-Sandbox-Mode",
            "X-Fake-Mode",
            "X-Stub-Mode",
            "X-Debug-Simulate",
            "X-Preview-Mode",
            "X-Trial-Mode",
            "X-Demo-Mode",
            "X-Bypass-Production",
            "X-Skip-Validation",
            "X-Force-Success",
            "X-Mock-Response",
            "X-Simulated-Response",
            "X-Test-Transaction",
            "X-Fake-Transaction",
            "X-No-Execute",
            "X-Pretend-Mode"
        };

        // Query parameters that indicate simulation mode - ALL BLOCKED
        private static readonly HashSet<string> BlockedQueryParams = new(StringComparer.OrdinalIgnoreCase)
        {
            "simulate",
            "simulation",
            "mock",
            "dryRun",
            "dry_run",
            "dryrun",
            "test",
            "testMode",
            "test_mode",
            "sandbox",
            "sandboxMode",
            "sandbox_mode",
            "fake",
            "fakeMode",
            "fake_mode",
            "stub",
            "stubMode",
            "stub_mode",
            "preview",
            "previewMode",
            "preview_mode",
            "trial",
            "demo",
            "demoMode",
            "demo_mode",
            "debug",
            "debugMode",
            "debug_mode",
            "noExecute",
            "no_execute",
            "skipExecution",
            "skip_execution",
            "pretend"
        };

        // Regex patterns for detecting simulation in request bodies
        private static readonly Regex[] BlockedBodyPatterns = new[]
        {
            new Regex(@"""simulate""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""simulation""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""simulationMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""mock""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""mockMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""dryRun""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""dry_run""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""testMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""test_mode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""sandboxMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""sandbox_mode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""fakeMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""fake_mode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""stubMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""stub_mode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""previewMode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""preview_mode""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""noExecute""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""no_execute""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""skipExecution""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""skip_execution""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""isSimulation""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""is_simulation""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""isMock""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""is_mock""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""isTest""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""is_test""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""isDryRun""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled),
            new Regex(@"""is_dry_run""\s*:\s*true", RegexOptions.IgnoreCase | RegexOptions.Compiled)
        };

        public SimulationGuardMiddleware(
            RequestDelegate next,
            ILogger<SimulationGuardMiddleware> logger)
        {
            _next = next;
            _logger = logger;
        }

        public async Task InvokeAsync(HttpContext context, IAuditTrail auditTrail)
        {
            var koreId = context.Items.TryGetValue("KoreID", out var id) ? id?.ToString() : "UNKNOWN";

            // Check for blocked headers
            var blockedHeader = CheckBlockedHeaders(context);
            if (blockedHeader != null)
            {
                await RejectSimulationAttempt(context, auditTrail, koreId, "BLOCKED_HEADER", blockedHeader);
                return;
            }

            // Check for blocked query parameters
            var blockedParam = CheckBlockedQueryParams(context);
            if (blockedParam != null)
            {
                await RejectSimulationAttempt(context, auditTrail, koreId, "BLOCKED_QUERY_PARAM", blockedParam);
                return;
            }

            // Check request body for simulation patterns (only for POST/PUT/PATCH with JSON content)
            if (ShouldInspectBody(context))
            {
                context.Request.EnableBuffering();
                var body = await ReadRequestBody(context);
                var blockedPattern = CheckBlockedBodyPatterns(body);
                if (blockedPattern != null)
                {
                    await RejectSimulationAttempt(context, auditTrail, koreId, "BLOCKED_BODY_PATTERN", blockedPattern);
                    return;
                }
                // Reset body stream position for downstream handlers
                context.Request.Body.Position = 0;
            }

            // Log successful production mode validation
            _logger.LogDebug(
                "SimulationGuard: Request validated for production mode | KoreID: {KoreId} | Path: {Path}",
                koreId, context.Request.Path);

            await _next(context);
        }

        private string? CheckBlockedHeaders(HttpContext context)
        {
            foreach (var header in BlockedHeaders)
            {
                if (context.Request.Headers.TryGetValue(header, out var value))
                {
                    var valueStr = value.ToString().ToLowerInvariant();
                    if (valueStr == "true" || valueStr == "1" || valueStr == "yes" || valueStr == "on")
                    {
                        return $"{header}={value}";
                    }
                }
            }
            return null;
        }

        private string? CheckBlockedQueryParams(HttpContext context)
        {
            foreach (var param in BlockedQueryParams)
            {
                if (context.Request.Query.TryGetValue(param, out var value))
                {
                    var valueStr = value.ToString().ToLowerInvariant();
                    if (valueStr == "true" || valueStr == "1" || valueStr == "yes" || valueStr == "on" || string.IsNullOrEmpty(valueStr))
                    {
                        return $"{param}={value}";
                    }
                }
            }
            return null;
        }

        private bool ShouldInspectBody(HttpContext context)
        {
            var method = context.Request.Method.ToUpperInvariant();
            if (method != "POST" && method != "PUT" && method != "PATCH")
            {
                return false;
            }

            var contentType = context.Request.ContentType?.ToLowerInvariant() ?? "";
            return contentType.Contains("application/json") || contentType.Contains("text/json");
        }

        private async Task<string> ReadRequestBody(HttpContext context)
        {
            try
            {
                using var reader = new System.IO.StreamReader(
                    context.Request.Body,
                    System.Text.Encoding.UTF8,
                    detectEncodingFromByteOrderMarks: false,
                    bufferSize: 1024,
                    leaveOpen: true);
                return await reader.ReadToEndAsync();
            }
            catch
            {
                return string.Empty; // Production: empty string return
            }
        }

        private string? CheckBlockedBodyPatterns(string body)
        {
            if (string.IsNullOrWhiteSpace(body))
            {
                return null;
            }

            foreach (var pattern in BlockedBodyPatterns)
            {
                if (pattern.IsMatch(body))
                {
                    return pattern.ToString();
                }
            }
            return null;
        }

        private async Task RejectSimulationAttempt(
            HttpContext context,
            IAuditTrail auditTrail,
            string koreId,
            string rejectionType,
            string rejectionDetail)
        {
            var clientIp = context.Connection.RemoteIpAddress?.ToString() ?? "UNKNOWN";
            var userAgent = context.Request.Headers["User-Agent"].ToString();

            _logger.LogCritical(
                "SIMULATION GUARD VIOLATION: {RejectionType} | Detail: {Detail} | KoreID: {KoreId} | Path: {Path} | IP: {IP} | UserAgent: {UserAgent}",
                rejectionType, rejectionDetail, koreId, context.Request.Path, clientIp, userAgent);

            await auditTrail.LogAsync("SimulationGuardViolation", new
            {
                koreId,
                rejectionType,
                rejectionDetail,
                path = context.Request.Path.Value,
                method = context.Request.Method,
                clientIp,
                userAgent,
                timestamp = DateTime.UtcNow,
                severity = "CRITICAL"
            });

            context.Response.StatusCode = StatusCodes.Status403Forbidden;
            context.Response.ContentType = "application/json";

            var response = new
            {
                error = "SIMULATION_MODE_BLOCKED",
                message = "KoreNet operates in PRODUCTION MODE ONLY. Simulation, mock, dry-run, and test modes are permanently disabled.",
                rejectionType,
                detail = "All transactions must be real. No simulations, mocks, stubs, or fake operations are permitted.",
                koreId,
                timestamp = DateTime.UtcNow.ToString("O"),
                documentation = "https://docs.korenet.cloud/production-mode"
            };

            await context.Response.WriteAsJsonAsync(response);
        }
    }

    /// <summary>
    /// Extension methods for Simulation Guard middleware
    /// </summary>
    public static class SimulationGuardMiddlewareExtensions
    {
        /// <summary>
        /// Adds Simulation Guard middleware to the pipeline.
        /// This middleware MUST be added early in the pipeline to block simulation attempts
        /// before any business logic is executed.
        /// </summary>
        public static IApplicationBuilder UseSimulationGuard(this IApplicationBuilder app)
        {
            return app.UseMiddleware<SimulationGuardMiddleware>();
        }
    }
}
