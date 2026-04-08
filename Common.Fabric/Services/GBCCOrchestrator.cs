using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface IGBCCOrchestrator
    {
        Task<GBCCResult> ExecuteFullGBCCAsync(CancellationToken ct = default);
        Task<GlobalCurrencyControlResult> ControlGlobalCurrencyAsync(CancellationToken ct = default);
        Task<CapitalControlResult> EnforceCapitalControlsAsync(CancellationToken ct = default);
        Task<BankingSystemMonitorResult> MonitorBankingSystemAsync(CancellationToken ct = default);
        Task<GBCCDirectiveResult> IssueDirectivesAsync(CancellationToken ct = default);
        Task<GBCCComplianceResult> ValidateComplianceAsync(CancellationToken ct = default);
    }

    public record GBCCResult(
        bool Success,
        string Phase,
        long TotalDirectivesIssued,
        long TotalBanksMonitored,
        string[] Errors,
        DateTimeOffset CompletedAt);

    public record GlobalCurrencyControlResult(
        bool Success,
        string CurrencyZone,
        long ControlActionsIssued,
        string[] ControlledCurrencies,
        string[] Errors);

    public record CapitalControlResult(
        bool Success,
        string ControlMode,
        long RestrictionCount,
        string[] AffectedJurisdictions,
        string[] Errors);

    public record BankingSystemMonitorResult(
        bool Success,
        long BanksOnline,
        long BanksOffline,
        long AlertsRaised,
        string[] Errors);

    public record GBCCDirectiveResult(
        bool Success,
        string DirectiveType,
        long DirectivesDispatched,
        string[] TargetBanks,
        string[] Errors);

    public record GBCCComplianceResult(
        bool Success,
        long ComplianceChecks,
        long Violations,
        string[] ViolatingSystems,
        string[] Errors);

    public class GBCCOrchestrator : IGBCCOrchestrator
    {
        private const int PARALLEL_CONCURRENCY = 20;

        private static readonly string[] GlobalBankingZones = new[]
        {
            "GBCC-ZA", "GBCC-US", "GBCC-GB", "GBCC-EU", "GBCC-AE",
            "GBCC-UG", "GBCC-CN", "GBCC-SG", "GBCC-HK", "GBCC-AU"
        };

        private static readonly string[] ControlledCurrencies = new[]
        {
            "ZAR", "USD", "GBP", "EUR", "AED", "UGX", "CNY", "SGD", "HKD", "AUD",
            "BTC", "ETH", "USDT", "USDC", "KOR"
        };

        private static readonly string[] ManagedBanks = new[]
        {
            "ABSA", "FNB", "Standard Bank", "Nedbank", "Capitec",
            "JP Morgan", "HSBC", "Barclays", "Deutsche Bank", "Citibank",
            "Standard Chartered", "Investec", "BOC", "ICBC", "DBS"
        };

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<GBCCOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        public GBCCOrchestrator(
            IHttpClientFactory httpClientFactory,
            ILogger<GBCCOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<GBCCResult> ExecuteFullGBCCAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[GBCC] ExecuteFullGBCC — INITIATED. Zones={Zones}", GlobalBankingZones.Length);
            var errors = new ConcurrentBag<string>();
            long totalDirectivesIssued = 0;
            long totalBanksMonitored = 0;

            try
            {
                var currencyControl = await ControlGlobalCurrencyAsync(ct);
                _logger.LogInformation("[GBCC] Phase 1 currency control complete — actions={Actions}", currencyControl.ControlActionsIssued);
                if (!currencyControl.Success) errors.Add("Phase 1: Currency control had partial failures.");

                var capitalControl = await EnforceCapitalControlsAsync(ct);
                _logger.LogInformation("[GBCC] Phase 2 capital controls complete — restrictions={Restrictions}", capitalControl.RestrictionCount);
                if (!capitalControl.Success) errors.Add("Phase 2: Capital controls had partial failures.");

                var bankingMonitor = await MonitorBankingSystemAsync(ct);
                _logger.LogInformation("[GBCC] Phase 3 banking monitor complete — online={Online}, offline={Offline}", bankingMonitor.BanksOnline, bankingMonitor.BanksOffline);
                Interlocked.Add(ref totalBanksMonitored, bankingMonitor.BanksOnline + bankingMonitor.BanksOffline);
                if (!bankingMonitor.Success) errors.Add("Phase 3: Banking system monitor had partial failures.");

                var directives = await IssueDirectivesAsync(ct);
                _logger.LogInformation("[GBCC] Phase 4 directives complete — dispatched={Dispatched}", directives.DirectivesDispatched);
                Interlocked.Add(ref totalDirectivesIssued, directives.DirectivesDispatched);
                if (!directives.Success) errors.Add("Phase 4: Directive issuance had partial failures.");

                var compliance = await ValidateComplianceAsync(ct);
                _logger.LogInformation("[GBCC] Phase 5 compliance complete — checks={Checks}, violations={Violations}", compliance.ComplianceChecks, compliance.Violations);
                if (!compliance.Success) errors.Add("Phase 5: Compliance validation had partial failures.");

                bool allSucceeded = currencyControl.Success && capitalControl.Success &&
                                    bankingMonitor.Success && directives.Success && compliance.Success;

                await _auditTrail.LogAsync("GBCC.ExecuteFullGBCC", new
                {
                    Status = allSucceeded ? "SUCCESS" : "PARTIAL",
                    Detail = $"TotalDirectivesIssued={totalDirectivesIssued}, TotalBanksMonitored={totalBanksMonitored}, Errors={errors.Count}"
                });

                return new GBCCResult(
                    Success: allSucceeded,
                    Phase: "COMPLETE",
                    TotalDirectivesIssued: totalDirectivesIssued,
                    TotalBanksMonitored: totalBanksMonitored,
                    Errors: errors.ToArray(),
                    CompletedAt: DateTimeOffset.UtcNow);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[GBCC] ExecuteFullGBCC — CRITICAL FAILURE.");
                errors.Add(ex.Message);
                await _auditTrail.LogAsync("GBCC.ExecuteFullGBCC", new
                {
                    Status = "FAILED",
                    Detail = ex.Message
                });
                return new GBCCResult(
                    Success: false,
                    Phase: "FAILED",
                    TotalDirectivesIssued: totalDirectivesIssued,
                    TotalBanksMonitored: totalBanksMonitored,
                    Errors: errors.ToArray(),
                    CompletedAt: DateTimeOffset.UtcNow);
            }
        }

        public async Task<GlobalCurrencyControlResult> ControlGlobalCurrencyAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[GBCC] ControlGlobalCurrency — INITIATED. Currencies={Count}", ControlledCurrencies.Length);
            var errors = new ConcurrentBag<string>();
            long controlActionsIssued = 0;
            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var tasks = new List<Task>();
            foreach (var currency in ControlledCurrencies)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var client = _httpClientFactory.CreateClient("FabricGateway");
                        var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var body = $"{{\"currency\":\"{currency}\",\"action\":\"CONTROL\",\"ts\":{ts}}}";
                        var sig = _lickSigner.Sign(body, ts);
                        var req = new HttpRequestMessage(HttpMethod.Post, $"/gbcc/currency-control/{currency}")
                        {
                            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
                        };
                        req.Headers.Add("X-LICK-Signature", sig);
                        var resp = await client.SendAsync(req, ct);
                        if (resp.IsSuccessStatusCode)
                            Interlocked.Increment(ref controlActionsIssued);
                        else
                            errors.Add($"Currency control failed for {currency}: {resp.StatusCode}");
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"Currency control exception for {currency}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }
            await Task.WhenAll(tasks);

            bool success = errors.IsEmpty;
            await _auditTrail.LogAsync("GBCC.ControlGlobalCurrency", new
            {
                Status = success ? "SUCCESS" : "PARTIAL",
                Detail = $"ControlActionsIssued={controlActionsIssued}, CurrencyCount={ControlledCurrencies.Length}"
            });

            return new GlobalCurrencyControlResult(
                Success: success,
                CurrencyZone: "GLOBAL",
                ControlActionsIssued: controlActionsIssued,
                ControlledCurrencies: ControlledCurrencies,
                Errors: errors.ToArray());
        }

        public async Task<CapitalControlResult> EnforceCapitalControlsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[GBCC] EnforceCapitalControls — INITIATED. Zones={Count}", GlobalBankingZones.Length);
            var errors = new ConcurrentBag<string>();
            long restrictionCount = 0;
            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var tasks = new List<Task>();
            foreach (var zone in GlobalBankingZones)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var client = _httpClientFactory.CreateClient("FabricGateway");
                        var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var body = $"{{\"zone\":\"{zone}\",\"action\":\"ENFORCE_CAPITAL_CONTROLS\",\"ts\":{ts}}}";
                        var sig = _lickSigner.Sign(body, ts);
                        var req = new HttpRequestMessage(HttpMethod.Post, $"/gbcc/capital-controls/{zone}")
                        {
                            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
                        };
                        req.Headers.Add("X-LICK-Signature", sig);
                        var resp = await client.SendAsync(req, ct);
                        if (resp.IsSuccessStatusCode)
                            Interlocked.Increment(ref restrictionCount);
                        else
                            errors.Add($"Capital control enforcement failed for {zone}: {resp.StatusCode}");
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"Capital control exception for {zone}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }
            await Task.WhenAll(tasks);

            bool success = errors.IsEmpty;
            await _auditTrail.LogAsync("GBCC.EnforceCapitalControls", new
            {
                Status = success ? "SUCCESS" : "PARTIAL",
                Detail = $"RestrictionCount={restrictionCount}, ZoneCount={GlobalBankingZones.Length}"
            });

            return new CapitalControlResult(
                Success: success,
                ControlMode: "FULL",
                RestrictionCount: restrictionCount,
                AffectedJurisdictions: GlobalBankingZones,
                Errors: errors.ToArray());
        }

        public async Task<BankingSystemMonitorResult> MonitorBankingSystemAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[GBCC] MonitorBankingSystem — INITIATED. Banks={Count}", ManagedBanks.Length);
            var errors = new ConcurrentBag<string>();
            long banksOnline = 0;
            long banksOffline = 0;
            long alertsRaised = 0;
            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var tasks = new List<Task>();
            foreach (var bank in ManagedBanks)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var client = _httpClientFactory.CreateClient("FabricGateway");
                        var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var body = $"{{\"bank\":\"{bank}\",\"action\":\"HEALTH_CHECK\",\"ts\":{ts}}}";
                        var sig = _lickSigner.Sign(body, ts);
                        var req = new HttpRequestMessage(HttpMethod.Post, $"/gbcc/bank-monitor/{Uri.EscapeDataString(bank)}")
                        {
                            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
                        };
                        req.Headers.Add("X-LICK-Signature", sig);
                        var resp = await client.SendAsync(req, ct);
                        if (resp.IsSuccessStatusCode)
                            Interlocked.Increment(ref banksOnline);
                        else
                        {
                            Interlocked.Increment(ref banksOffline);
                            Interlocked.Increment(ref alertsRaised);
                            errors.Add($"Bank offline: {bank} — {resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        Interlocked.Increment(ref banksOffline);
                        Interlocked.Increment(ref alertsRaised);
                        errors.Add($"Bank monitor exception for {bank}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }
            await Task.WhenAll(tasks);

            bool success = banksOffline == 0;
            await _auditTrail.LogAsync("GBCC.MonitorBankingSystem", new
            {
                Status = success ? "SUCCESS" : "PARTIAL",
                Detail = $"BanksOnline={banksOnline}, BanksOffline={banksOffline}, AlertsRaised={alertsRaised}"
            });

            return new BankingSystemMonitorResult(
                Success: success,
                BanksOnline: banksOnline,
                BanksOffline: banksOffline,
                AlertsRaised: alertsRaised,
                Errors: errors.ToArray());
        }

        public async Task<GBCCDirectiveResult> IssueDirectivesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[GBCC] IssueDirectives — INITIATED. Banks={Count}", ManagedBanks.Length);
            var errors = new ConcurrentBag<string>();
            long directivesDispatched = 0;
            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var tasks = new List<Task>();
            foreach (var bank in ManagedBanks)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var client = _httpClientFactory.CreateClient("FabricGateway");
                        var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var body = $"{{\"bank\":\"{bank}\",\"directive\":\"GBCC_OPERATIONAL_DIRECTIVE\",\"authority\":\"FULL\",\"ts\":{ts}}}";
                        var sig = _lickSigner.Sign(body, ts);
                        var req = new HttpRequestMessage(HttpMethod.Post, $"/gbcc/directives/{Uri.EscapeDataString(bank)}")
                        {
                            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
                        };
                        req.Headers.Add("X-LICK-Signature", sig);
                        var resp = await client.SendAsync(req, ct);
                        if (resp.IsSuccessStatusCode)
                            Interlocked.Increment(ref directivesDispatched);
                        else
                            errors.Add($"Directive dispatch failed for {bank}: {resp.StatusCode}");
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"Directive dispatch exception for {bank}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }
            await Task.WhenAll(tasks);

            bool success = errors.IsEmpty;
            await _auditTrail.LogAsync("GBCC.IssueDirectives", new
            {
                Status = success ? "SUCCESS" : "PARTIAL",
                Detail = $"DirectivesDispatched={directivesDispatched}, TargetBankCount={ManagedBanks.Length}"
            });

            return new GBCCDirectiveResult(
                Success: success,
                DirectiveType: "GBCC_OPERATIONAL_DIRECTIVE",
                DirectivesDispatched: directivesDispatched,
                TargetBanks: ManagedBanks,
                Errors: errors.ToArray());
        }

        public async Task<GBCCComplianceResult> ValidateComplianceAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[GBCC] ValidateCompliance — INITIATED.");
            var errors = new ConcurrentBag<string>();
            var violatingSystems = new ConcurrentBag<string>();
            long complianceChecks = 0;
            long violations = 0;
            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var allSystems = new List<string>();
            allSystems.AddRange(GlobalBankingZones);
            allSystems.AddRange(ManagedBanks);

            var tasks = new List<Task>();
            foreach (var system in allSystems)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var client = _httpClientFactory.CreateClient("FabricGateway");
                        var ts = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var body = $"{{\"system\":\"{system}\",\"action\":\"COMPLIANCE_CHECK\",\"ts\":{ts}}}";
                        var sig = _lickSigner.Sign(body, ts);
                        var req = new HttpRequestMessage(HttpMethod.Post, $"/gbcc/compliance/{Uri.EscapeDataString(system)}")
                        {
                            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
                        };
                        req.Headers.Add("X-LICK-Signature", sig);
                        var resp = await client.SendAsync(req, ct);
                        Interlocked.Increment(ref complianceChecks);
                        if (!resp.IsSuccessStatusCode)
                        {
                            Interlocked.Increment(ref violations);
                            violatingSystems.Add(system);
                        }
                    }
                    catch (Exception ex)
                    {
                        Interlocked.Increment(ref violations);
                        violatingSystems.Add(system);
                        errors.Add($"Compliance check exception for {system}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }
            await Task.WhenAll(tasks);

            bool success = violations == 0;
            await _auditTrail.LogAsync("GBCC.ValidateCompliance", new
            {
                Status = success ? "SUCCESS" : "PARTIAL",
                Detail = $"ComplianceChecks={complianceChecks}, Violations={violations}"
            });

            return new GBCCComplianceResult(
                Success: success,
                ComplianceChecks: complianceChecks,
                Violations: violations,
                ViolatingSystems: violatingSystems.ToArray(),
                Errors: errors.ToArray());
        }
    }
}
