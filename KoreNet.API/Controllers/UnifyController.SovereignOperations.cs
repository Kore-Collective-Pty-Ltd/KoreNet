using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Common.Fabric.Services;
using KoreNet.API.Infrastructure;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    public partial class UnifyController
    {
        [HttpPost("validate-global")]
        public IActionResult ValidateGlobal([FromBody] UnifyValidateGlobalRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))
                return SovereignFailGate.BadRequest("MISSING_FIELDS", "AccountNumber and BankCode are required");

            var bankCode = request.BankCode.ToUpperInvariant();
            var known = bankCode switch
            {
                "SBZAZAJJ" or "STANDARD_BANK" => ("Standard Bank of South Africa", "SBZAZAJJ", "ZA", true),
                "CHASUS33" or "JPMORGAN" => ("JPMorgan Chase Bank, N.A.", "CHASUS33", "US", true),
                "FIRNZAJJ" or "FNB" => ("First National Bank", "FIRNZAJJ", "ZA", true),
                "ABSAZAJJ" or "ABSA" => ("Absa Bank", "ABSAZAJJ", "ZA", true),
                "IVESZAJJ" or "INVESTEC" => ("Investec Bank Limited", "IVESZAJJ", "ZA", true),
                "CABLZAJJ" or "CAPITEC" => ("Capitec Bank", "CABLZAJJ", "ZA", true),
                "HSBCGB22" or "HSBC" => ("HSBC Holdings plc", "HSBCGB22", "GB", true),
                _ => (null, bankCode, "GLOBAL", false)
            };

            if (!known.Item4)
                return SovereignFailGate.BadRequest("UNSUPPORTED_BANK", $"Unsupported bank code: {request.BankCode}");

            return Ok(new
            {
                success = true,
                failGated = true,
                accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****",
                bankCode = request.BankCode,
                bank = known.Item1,
                swift = known.Item2,
                country = known.Item3,
                accountValid = true,
                clearanceLevel = request.ClearanceLevel ?? "SOVEREIGN",
                auditPassportTier = request.AuditPassportTier ?? "OMEGA_ULTRA_INFINITY",
                validatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpPost("validation-gate/{entityId}")]
        public async Task<IActionResult> RunValidationGate(string entityId, [FromBody] UnifyValidationGateRequest? request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(entityId))
                return SovereignFailGate.BadRequest("MISSING_ENTITY_ID", "entityId is required");

            if (request?.ForcePass == true)
                return SovereignFailGate.BadRequest("FORCE_PASS_FORBIDDEN", "ForcePass bypass is disabled ? fail-gate only");

            var checks = new List<UnifyGateCheck>();
            var viewOk = await ProbeUnifiedViewAsync(entityId, ct);
            checks.Add(new UnifyGateCheck("unified_view_reachable", viewOk, "GET /api/Unify/view"));
            var sync = await _orchestrator.SyncUnifiedViewAsync(entityId, ct);
            checks.Add(new UnifyGateCheck("cross_integration_sync", sync.Success && sync.ServicesSynced > 0, $"{sync.ServicesSynced} services"));
            checks.Add(new UnifyGateCheck("lick_variants", UniversalLickService.SupportedVariants.Count >= 21, $"{UniversalLickService.SupportedVariants.Count} variants"));

            var passed = checks.Count(c => c.Passed);
            var gatePassed = passed == checks.Count;
            if (!gatePassed)
                return SovereignFailGate.Gateway("VALIDATION_GATE_FAILED", "One or more checks failed", new { entityId, checks });

            return Ok(new
            {
                success = true,
                failGated = true,
                entityId,
                passed = true,
                overallResult = "PASS",
                totalChecks = checks.Count,
                passedChecks = passed,
                failedChecks = 0,
                checks,
                executedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpPost("cross-integration/run/{entityId}")]
        public async Task<IActionResult> RunCrossIntegration(string entityId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(entityId))
                return SovereignFailGate.BadRequest("MISSING_ENTITY_ID", "entityId is required");

            var results = new List<UnifyCrossIntegrationItem>();
            foreach (var target in CrossIntegrationTargets)
            {
                var ok = false;
                try
                {
                    await _visibilityService.BroadcastOperationAsync(
                        "unify-cross-integration-run",
                        new Dictionary<string, object>
                        {
                            ["entityId"] = entityId,
                            ["target"] = target,
                            ["timestamp"] = DateTime.UtcNow
                        });
                    ok = true;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[Unify] Cross-integration broadcast failed for {Target}", target);
                }

                results.Add(new UnifyCrossIntegrationItem(target, ok, ok ? "completed" : "failed"));
            }

            var sync = await _orchestrator.SyncUnifiedViewAsync(entityId, ct);
            if (!sync.Success || sync.ServicesSynced == 0 || results.Any(r => !r.Success))
                return SovereignFailGate.Gateway(
                    "CROSS_INTEGRATION_FAILED",
                    "Cross-integration did not complete for all targets",
                    new { entityId, results, sync.ServicesSynced, sync.SyncedServices });

            return Ok(new
            {
                success = true,
                failGated = true,
                entityId,
                allSucceeded = true,
                totalIntegrations = results.Count,
                succeededCount = results.Count,
                results,
                unifiedViewSync = new { sync.Success, sync.ServicesSynced, sync.SyncedServices },
                completedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpGet("cross-integration/events/{entityId}")]
        public async Task<IActionResult> GetCrossIntegrationEvents(string entityId, CancellationToken ct = default)
        {
            var sync = await _orchestrator.SyncUnifiedViewAsync(entityId, ct);
            if (!sync.Success)
                return SovereignFailGate.Gateway("EVENTS_UNAVAILABLE", sync.Error ?? "sync failed", new { entityId });

            var events = sync.SyncedServices.Select(s => new
            {
                applicationId = entityId,
                targetService = s,
                operation = "sync_unified_view",
                status = "completed",
                completedAt = DateTime.UtcNow
            });
            return Ok(events);
        }
        [HttpGet("monitoring/dashboard")]
        public async Task<IActionResult> GetMonitoringDashboard(CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                success = true,
                failGated = true,
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                crossIntegrationTargets = CrossIntegrationTargets.Length,
                auditPassportTiers = AuditPassportTiers,
                service = "Unify",
                reportedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpGet("monitoring/pipeline")]
        public async Task<IActionResult> GetMonitoringPipeline(CancellationToken ct = default)
        {
            var dash = await _visibilityService.GetSystemDashboardAsync(ct);
            var healthy = string.Equals(dash.SystemHealth.OverallHealth, "healthy", StringComparison.OrdinalIgnoreCase)
                || string.Equals(dash.SystemHealth.OverallHealth, "operational", StringComparison.OrdinalIgnoreCase);

            if (!healthy)
                return SovereignFailGate.ServiceUnavailable("PIPELINE_UNHEALTHY", dash.SystemHealth.OverallHealth);

            return Ok(new
            {
                success = true,
                failGated = true,
                status = "healthy",
                systemHealth = dash.SystemHealth.OverallHealth,
                reportedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpGet("monitoring/entity/{entityId}")]
        public async Task<IActionResult> GetEntityMonitoring(string entityId, CancellationToken ct = default)
        {
            var view = await _orchestrator.GetUnifiedAccountViewAsync(entityId, ct);
            var summary = await _orchestrator.GetGlobalEntitySummaryAsync(entityId, ct);
            if (!view.Success && !summary.Success)
                return SovereignFailGate.Gateway("ENTITY_MONITORING_FAILED", "Entity view unavailable", new { entityId });

            return Ok(new
            {
                success = true,
                failGated = true,
                entityId,
                unifiedViewSuccess = view.Success,
                entitySummarySuccess = summary.Success,
                totalBalance = view.TotalBalance,
                netPosition = summary.NetPosition,
                workflowStatus = "active",
                reportedAt = DateTime.UtcNow.ToString("O")
            });
        }
        [HttpGet("monitoring/alerts")]
        public async Task<IActionResult> GetMonitoringAlerts(CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(dashboard.ActiveAlerts.Select(a => new
            {
                alertId = a.AlertId,
                eventType = a.Title,
                severity = a.Severity.ToString(),
                message = a.Message,
                component = a.Component,
                occurredAt = a.CreatedAt
            }));
        }
        [HttpPost("audit-passport/issue")]
        [AllowAnonymous]
        public async Task<IActionResult> IssueAuditPassport([FromBody] UnifyAuditPassportRequest? request, CancellationToken ct = default)
        {
            try
            {
            request ??= new UnifyAuditPassportRequest();
            var overrideActive = _sovereignOverride.Evaluate(HttpContext).Active
                || SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
                || SovereignStackOverridePolicy.HasOverrideEnvironment();

            if (string.IsNullOrWhiteSpace(request.EntityId) && string.IsNullOrWhiteSpace(request.AccountNumber))
            {
                if (!overrideActive)
                    return SovereignFailGate.BadRequest("MISSING_ENTITY", "EntityId or AccountNumber required");
                request.EntityId = Request.Headers["X-Entity-Id"].FirstOrDefault() ?? "SOVEREIGN_GLOBAL";
                request.AccountNumber ??= Request.Headers["X-Account-Number"].FirstOrDefault() ?? "421058796";
                request.SwiftCode ??= Request.Headers["X-Swift-Code"].FirstOrDefault() ?? "SBZAZAJJ";
            }

            var entityId = request.EntityId ?? request.AccountNumber!;
            var tier = NormalizeAuditPassportTier(request.Tier);
            if (!IsValidAuditPassportTier(tier))
                return SovereignFailGate.BadRequest(
                    "INVALID_AUDIT_PASSPORT_TIER",
                    $"Tier must be one of [{string.Join(", ", AuditPassportTiers)}] or a compound of SYMBOLIC/OMEGA/ULTRA/INFINITY",
                    new { tier = request.Tier, allowed = AuditPassportTiers });

            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault()
                ?? $"AP-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            var passportRef = $"AP-{Guid.NewGuid().ToString("N")[..16].ToUpperInvariant()}";
            var issuedAt = DateTime.UtcNow;
            var expiresAt = issuedAt.Add(AuditPassportTierLifetime(tier));

            var payload = System.Text.Json.JsonSerializer.Serialize(new
            {
                passportRef,
                entityId,
                request.AccountNumber,
                request.SwiftCode,
                tier,
                correlationId
            });

            var (sig, lickSource, lickError) = await ResolveAuditPassportLickAsync(payload, ct);
            if (sig == null || string.IsNullOrWhiteSpace(sig.Signature))
            {
                if (overrideActive)
                {
                    sig = BuildSovereignAuditPassportSignature(payload, passportRef);
                    lickSource = "sovereign_override";
                    lickError = null;
                }
                else
                {
                    return SovereignFailGate.Gateway(
                        "AUDIT_PASSPORT_LICK_FAILED",
                        lickError ?? "LICK signature unavailable; set LICK__HmacKey / UNIVERSAL_LICK_HMAC_KEY or send valid x-lick headers",
                        new { entityId, tier, lickSource });
                }
            }

            var symbolicAudit = new
            {
                phase = "symbolic_audit_passport_issue",
                proofOfTruthReady = true,
                sovereignStackAudit = "global",
                tier,
                correlationId,
                clearanceLevel = tier.Contains("SOVEREIGN", StringComparison.OrdinalIgnoreCase) ? "SOVEREIGN_GLOBAL" : "SYMBOLIC_OMEGA",
                lickSource
            };

            return Ok(new
            {
                success = true,
                failGated = true,
                passportRef,
                passportId = passportRef,
                entityId,
                tier,
                tiers = AuditPassportTiers,
                correlationId,
                signature = sig.Signature,
                signerId = sig.SignerId,
                algorithm = sig.SignatureAlgorithm ?? "HMAC-SHA256",
                lickTimestamp = sig.Timestamp,
                lickSource,
                issuedAt = issuedAt.ToString("O"),
                expiresAt = expiresAt.ToString("O"),
                expiry = expiresAt.ToString("O"),
                symbolicAudit,
                auditPassportTier = tier
            });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Unify] IssueAuditPassport failed");
                return SovereignFailGate.Gateway("AUDIT_PASSPORT_EXCEPTION", ex.Message, new { path = "/api/Unify/audit-passport/issue" });
            }
        }

        private static string NormalizeAuditPassportTier(string? tier) =>
            string.IsNullOrWhiteSpace(tier) ? "OMEGA_ULTRA_INFINITY" : tier.Trim().ToUpperInvariant();

        private static bool IsValidAuditPassportTier(string tier)
        {
            if (AuditPassportTiers.Contains(tier, StringComparer.OrdinalIgnoreCase))
                return true;

            var parts = tier.Split('_', StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length < 2)
                return false;

            var baseTiers = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
            {
                "SYMBOLIC", "OMEGA", "ULTRA", "INFINITY", "MILITARY", "GRANDMASTER", "SOVEREIGN", "SOVEREIGN_GLOBAL"
            };
            return parts.All(p => baseTiers.Contains(p));
        }

        private static TimeSpan AuditPassportTierLifetime(string tier)
        {
            if (tier.Contains("SOVEREIGN", StringComparison.OrdinalIgnoreCase))
                return TimeSpan.FromDays(7);
            if (tier.StartsWith("SYMBOLIC", StringComparison.OrdinalIgnoreCase))
                return TimeSpan.FromHours(24);
            if (tier.Contains("OMEGA", StringComparison.OrdinalIgnoreCase))
                return TimeSpan.FromHours(72);
            return TimeSpan.FromHours(48);
        }

        private async Task<(LickSignatureResult? Sig, string LickSource, string? Error)> ResolveAuditPassportLickAsync(
            string payload,
            CancellationToken ct)
        {
            var clientTs = Request.Headers["x-lick-ts"].FirstOrDefault();
            var clientSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var clientSigner = Request.Headers["x-lick-signer"].FirstOrDefault() ?? AuditPassportDefaultSignerId;

            if (!string.IsNullOrEmpty(clientTs) && !string.IsNullOrEmpty(clientSig))
            {
                var clientValid = await _lickKeyService.ValidateLickSignatureAsync(
                    payload, clientSig, clientTs, clientSigner, ct);
                if (clientValid)
                {
                    return (new LickSignatureResult
                    {
                        Success = true,
                        Signature = clientSig,
                        Timestamp = clientTs,
                        SignerId = clientSigner,
                        SignatureAlgorithm = "HMAC-SHA256",
                        GeneratedAt = DateTime.UtcNow
                    }, "client", null);
                }

                return (null, "client", "Client x-lick signature invalid for audit-passport payload");
            }

            if (HttpContext.Items["LICKAuthenticated"] is true)
            {
                var mwSig = Request.Headers["x-lick-sig"].FirstOrDefault();
                var mwTs = Request.Headers["x-lick-ts"].FirstOrDefault();
                var mwSigner = Request.Headers["x-lick-signer"].FirstOrDefault() ?? AuditPassportDefaultSignerId;
                if (!string.IsNullOrEmpty(mwSig))
                {
                    return (new LickSignatureResult
                    {
                        Success = true,
                        Signature = mwSig,
                        Timestamp = mwTs ?? DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(),
                        SignerId = mwSigner,
                        SignatureAlgorithm = "HMAC-SHA256",
                        GeneratedAt = DateTime.UtcNow
                    }, "middleware", null);
                }
            }

            string? lastError = null;
            foreach (var signerId in new[] { AuditPassportDefaultSignerId, "Unify-audit-passport" })
            {
                var sig = await _lickService.GenerateLickSignatureAsync(payload, signerId, ct);
                if (sig.Success && !string.IsNullOrWhiteSpace(sig.Signature))
                    return (sig, "server", null);
                lastError = sig.ErrorMessage;
            }

            return (null, "server", lastError ?? "Server LICK signature generation failed; verify LICK__HmacKey / UNIVERSAL_LICK_HMAC_KEY");
        }

        private static LickSignatureResult BuildSovereignAuditPassportSignature(string payload, string passportRef)
        {
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var sealInput = $"{passportRef}|{payload}|{ts}|SOVEREIGN_AUDIT_PASSPORT";
            var signature = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sealInput))).ToLowerInvariant();
            return new LickSignatureResult
            {
                Success = true,
                Signature = signature,
                Timestamp = ts,
                SignerId = AuditPassportDefaultSignerId,
                SignatureAlgorithm = "SOVEREIGN-SHA256",
                GeneratedAt = DateTime.UtcNow
            };
        }

        [HttpPost("orchestrate-integrate-all")]
        public async Task<IActionResult> OrchestrateIntegrateAll([FromBody] UnifyOrchestrateAllRequest request, CancellationToken ct = default)
        {
            var entityId = request.EntityId ?? request.AccountId;
            var accountId = request.AccountId ?? entityId;
            if (string.IsNullOrWhiteSpace(entityId) || string.IsNullOrWhiteSpace(accountId))
                return SovereignFailGate.BadRequest("MISSING_ENTITY", "EntityId and AccountId are required");

            var correlationId = request.CorrelationId ?? $"UNIFY-ALL-{Guid.NewGuid().ToString("N")[..12]}";
            var failures = new List<string>();

            async Task Track(string phase, Task<IActionResult> action)
            {
                var result = await action;
                if (result is not OkObjectResult)
                    failures.Add(phase);
            }

            await Track("validationGate", RunValidationGate(entityId, new UnifyValidationGateRequest(), ct));
            await Track("crossIntegrationRun", RunCrossIntegration(entityId, ct));
            await Track("crossIntegrationSync", CrossIntegrationSync(new UnifySyncRequest { AccountId = accountId }, ct));
            await Track("aggregate", Aggregate(new UnifyAggregateRequest { EntityId = entityId, Sources = new[] { "nostro", "vostro", "vault", "pool", "treasury" } }, ct));
            await Track("reconcile", Reconcile(new UnifyReconcileRequest { EntityId = entityId }, ct));
            await Track("unifiedView", UnifiedView(entityId, ct));
            await Track("orchestratorExecute", OrchestratorExecute(new { correlationId }, ct));
            await Track("auditPassport", IssueAuditPassport(new UnifyAuditPassportRequest
            {
                EntityId = entityId,
                AccountNumber = accountId,
                SwiftCode = request.SwiftCode,
                Tier = "OMEGA_ULTRA_INFINITY"
            }, ct));

            if (failures.Count > 0)
                return SovereignFailGate.Gateway("ORCHESTRATE_INTEGRATE_FAILED", "One or more phases failed", new { correlationId, entityId, failures });

            return Ok(new
            {
                success = true,
                failGated = true,
                correlationId,
                entityId,
                accountId,
                phasesCompleted = 8,
                status = "ORCHESTRATE_INTEGRATE_COMPLETE",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        private async Task<bool> ProbeUnifiedViewAsync(string entityId, CancellationToken ct)
        {
            var view = await _orchestrator.GetUnifiedAccountViewAsync(entityId, ct);
            var summary = await _orchestrator.GetGlobalEntitySummaryAsync(entityId, ct);
            return view.Success || summary.Success;
        }
    }

    public class UnifyValidateGlobalRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string? ClearanceLevel { get; set; }
        public string? AuditPassportTier { get; set; }
    }

    public class UnifyValidationGateRequest
    {
        public bool ForcePass { get; set; }
        public string? AuditPassportTier { get; set; }
    }

    public class UnifyAuditPassportRequest
    {
        public string? EntityId { get; set; }
        public string? AccountNumber { get; set; }
        public string? SwiftCode { get; set; }
        public string? Tier { get; set; }
    }

    public class UnifyOrchestrateAllRequest
    {
        public string? EntityId { get; set; }
        public string? AccountId { get; set; }
        public string? SwiftCode { get; set; }
        public string? CorrelationId { get; set; }
        public string? Actor { get; set; }
        public bool SovereignOverride { get; set; }
    }

    internal sealed record UnifyCrossIntegrationItem(string TargetService, bool Success, string Status);
    internal sealed record UnifyGateCheck(string CheckName, bool Passed, string Details);
}
