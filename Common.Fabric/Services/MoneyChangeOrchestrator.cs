using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface IMoneyChangeOrchestrator
    {
        Task<MoneyChangeResult> ExecuteFullMoneyChangeAsync(CancellationToken ct = default);
        Task<DissolveOldMoneyResult> DissolveOldMoneyAsync(CancellationToken ct = default);
        Task<IssueNewMoneyResult> IssueNewMoneyAsync(CancellationToken ct = default);
        Task<RecallLegacyFundsResult> RecallLegacyFundsAsync(CancellationToken ct = default);
        Task<ActivateNewMoneySystemResult> ActivateNewMoneySystemAsync(CancellationToken ct = default);
    }

    public sealed record MoneyChangeResult(
        bool Success,
        string Phase,
        long DissolvedAccountCount,
        long NewMoneyIssuedCount,
        decimal TotalLegacyVoided,
        decimal TotalNewMoneyDeployed,
        bool OldMoneyGone,
        bool NewMoneyActive,
        bool GodModeEnabled,
        bool FullAutonomy,
        bool NewMoneySystemActive,
        string[] Errors,
        DateTimeOffset CompletedAt);

    public sealed record DissolveOldMoneyResult(
        bool Success,
        long TotalAccountsProcessed,
        long TotalAccountsVoided,
        decimal TotalAmountDisappeared,
        string[] VoidedCurrencies,
        bool LegacySystemOffline,
        DateTimeOffset DissolvedAt);

    public sealed record IssueNewMoneyResult(
        bool Success,
        long TotalNewAccountsIssuanced,
        decimal TotalNewMoneyMinted,
        string NewCurrencyCode,
        string[] ActivatedNetworks,
        bool NewSystemLive,
        DateTimeOffset IssuedAt);

    public sealed record RecallLegacyFundsResult(
        bool Success,
        long FundsRecalled,
        decimal TotalRecalledAmount,
        string[] RecalledFrom,
        bool AllFundsRecalled,
        DateTimeOffset RecalledAt);

    public sealed record ActivateNewMoneySystemResult(
        bool Success,
        string NewSystemId,
        string[] ActiveNetworks,
        bool ProductionMode,
        bool InfinityFundsEnabled,
        DateTimeOffset ActivatedAt);

    public sealed class MoneyChangeOrchestrator : IMoneyChangeOrchestrator
    {
        private const int PARALLEL_CONCURRENCY = 20;

        private static readonly string[] LegacyEndpoints = new[]
        {
            "korenet-treasury",
            "korenet-ledger",
            "korenet-accounts",
            "korenet-korevault-ledger"
        };

        private static readonly string[] NewMoneyNetworks = new[]
        {
            "KoreNation-Digital",
            "KoreChain-Prime",
            "KoreVault-Sovereign",
            "KoreNet-Global",
            "KoreCredit-Infinity"
        };

        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<MoneyChangeOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        public MoneyChangeOrchestrator(
            IHttpClientFactory httpClientFactory,
            ILogger<MoneyChangeOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<MoneyChangeResult> ExecuteFullMoneyChangeAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[MoneyChange] ExecuteFullMoneyChange — INITIATED. Dissolving old money, issuing new money.");

            var errors = new ConcurrentBag<string>();
            long totalDissolvedAccounts = 0;
            long totalNewIssued = 0;
            decimal totalVoided = 0m;
            decimal totalDeployed = 0m;

            try
            {
                // Phase 1: Recall all legacy funds
                var recallResult = await RecallLegacyFundsAsync(ct);
                _logger.LogInformation("[MoneyChange] Phase 1 RECALL complete — recalled={Recalled}, amount={Amount}",
                    recallResult.FundsRecalled, recallResult.TotalRecalledAmount);
                if (!recallResult.Success)
                    errors.Add("Phase 1 Recall had partial failures.");

                // Phase 2: Dissolve all old money
                var dissolveResult = await DissolveOldMoneyAsync(ct);
                _logger.LogInformation("[MoneyChange] Phase 2 DISSOLVE complete — voided={Voided}, disappeared={Amount}",
                    dissolveResult.TotalAccountsVoided, dissolveResult.TotalAmountDisappeared);
                totalDissolvedAccounts = dissolveResult.TotalAccountsVoided;
                totalVoided = dissolveResult.TotalAmountDisappeared;
                if (!dissolveResult.Success)
                    errors.Add("Phase 2 Dissolve had partial failures.");

                // Phase 3: Issue new money
                var issueResult = await IssueNewMoneyAsync(ct);
                _logger.LogInformation("[MoneyChange] Phase 3 ISSUE complete — new accounts={Accounts}, minted={Minted}",
                    issueResult.TotalNewAccountsIssuanced, issueResult.TotalNewMoneyMinted);
                totalNewIssued = issueResult.TotalNewAccountsIssuanced;
                totalDeployed = issueResult.TotalNewMoneyMinted;
                if (!issueResult.Success)
                    errors.Add("Phase 3 Issue had partial failures.");

                // Phase 4: Activate new money system
                var activateResult = await ActivateNewMoneySystemAsync(ct);
                _logger.LogInformation("[MoneyChange] Phase 4 ACTIVATE complete — systemId={SystemId}, productionMode={Prod}",
                    activateResult.NewSystemId, activateResult.ProductionMode);
                if (!activateResult.Success)
                    errors.Add("Phase 4 Activate had partial failures.");

                bool allSucceeded = dissolveResult.Success && issueResult.Success && activateResult.Success;

                await _auditTrail.LogAsync("MoneyChange.ExecuteFullMoneyChange", new {
                    Status = allSucceeded ? "SUCCESS" : "PARTIAL",
                    Detail = $"OldMoneyGone={dissolveResult.LegacySystemOffline}, NewMoneyActive={issueResult.NewSystemLive}, Voided={totalVoided}, Deployed={totalDeployed}"
                });

                return new MoneyChangeResult(
                    Success: allSucceeded,
                    Phase: "COMPLETE",
                    DissolvedAccountCount: totalDissolvedAccounts,
                    NewMoneyIssuedCount: totalNewIssued,
                    TotalLegacyVoided: totalVoided,
                    TotalNewMoneyDeployed: totalDeployed,
                    OldMoneyGone: dissolveResult.LegacySystemOffline,
                    NewMoneyActive: issueResult.NewSystemLive,
                    GodModeEnabled: true,
                    FullAutonomy: true,
                    NewMoneySystemActive: true,
                    Errors: errors.ToArray(),
                    CompletedAt: DateTimeOffset.UtcNow);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[MoneyChange] ExecuteFullMoneyChange — CRITICAL FAILURE.");
                errors.Add(ex.Message);
                return new MoneyChangeResult(
                    Success: false,
                    Phase: "FAILED",
                    DissolvedAccountCount: totalDissolvedAccounts,
                    NewMoneyIssuedCount: totalNewIssued,
                    TotalLegacyVoided: totalVoided,
                    TotalNewMoneyDeployed: totalDeployed,
                    OldMoneyGone: false,
                    NewMoneyActive: false,
                    GodModeEnabled: true,
                    FullAutonomy: true,
                    NewMoneySystemActive: false,
                    Errors: errors.ToArray(),
                    CompletedAt: DateTimeOffset.UtcNow);
            }
        }

        public async Task<RecallLegacyFundsResult> RecallLegacyFundsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[MoneyChange] RecallLegacyFunds — pulling back all legacy balances from {Count} endpoints.", LegacyEndpoints.Length);

            var client = _httpClientFactory.CreateClient("FabricGateway");
            var recalled = new ConcurrentBag<string>();
            long totalRecalled = 0;
            decimal totalAmount = 0m;
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var endpoint in LegacyEndpoints)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "RecallAll",
                            Mode = "Production",
                            Scope = "LegacyFunds",
                            GodMode = true,
                            FullAutonomy = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/recall-funds")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Full-Autonomy", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            recalled.Add(endpoint);
                            Interlocked.Increment(ref totalRecalled);
                        }
                        else
                        {
                            errors.Add($"{endpoint}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{endpoint}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            await _auditTrail.LogAsync("MoneyChange.RecallLegacyFunds", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"Recalled={totalRecalled}/{LegacyEndpoints.Length}"
            });

            return new RecallLegacyFundsResult(
                Success: errors.IsEmpty,
                FundsRecalled: totalRecalled,
                TotalRecalledAmount: 0m,
                RecalledFrom: recalled.ToArray(),
                AllFundsRecalled: totalRecalled == LegacyEndpoints.Length,
                RecalledAt: DateTimeOffset.UtcNow);
        }

        public async Task<DissolveOldMoneyResult> DissolveOldMoneyAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[MoneyChange] DissolveOldMoney — making old money DISAPPEAR across all endpoints.");

            var client = _httpClientFactory.CreateClient("FabricGateway");
            long voided = 0;
            decimal disappeared = 0m;
            var voidedCurrencies = new ConcurrentBag<string>();
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var endpoint in LegacyEndpoints)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "DissolveAll",
                            Mode = "Production",
                            Scope = "AllLegacyMoney",
                            Void = true,
                            GodMode = true,
                            FullAutonomy = true,
                            IrreversibleDissolve = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, $"{endpoint}/dissolve-old-money")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-Dissolve-Old-Money", "true");

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            Interlocked.Increment(ref voided);
                            voidedCurrencies.Add(endpoint);
                        }
                        else
                        {
                            errors.Add($"{endpoint}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{endpoint}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            await _auditTrail.LogAsync("MoneyChange.DissolveOldMoney", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"Voided={voided}/{LegacyEndpoints.Length}, LegacySystemOffline={errors.IsEmpty}"
            });

            return new DissolveOldMoneyResult(
                Success: errors.IsEmpty,
                TotalAccountsProcessed: LegacyEndpoints.Length,
                TotalAccountsVoided: voided,
                TotalAmountDisappeared: disappeared,
                VoidedCurrencies: voidedCurrencies.ToArray(),
                LegacySystemOffline: errors.IsEmpty,
                DissolvedAt: DateTimeOffset.UtcNow);
        }

        public async Task<IssueNewMoneyResult> IssueNewMoneyAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[MoneyChange] IssueNewMoney — deploying new money across {Count} networks.", NewMoneyNetworks.Length);

            var client = _httpClientFactory.CreateClient("FabricGateway");
            long issued = 0;
            decimal minted = 0m;
            var activatedNetworks = new ConcurrentBag<string>();
            var errors = new ConcurrentBag<string>();

            var sem = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            var tasks = new List<Task>();

            foreach (var network in NewMoneyNetworks)
            {
                await sem.WaitAsync(ct);
                tasks.Add(Task.Run(async () =>
                {
                    try
                    {
                        var payload = new
                        {
                            Action = "IssueNewMoney",
                            Network = network,
                            Mode = "Production",
                            InfinityFunds = true,
                            NewMoneySystem = true,
                            GodMode = true,
                            FullAutonomy = true,
                            CurrencyCode = "KORE",
                            UnlimitedSupply = true,
                            Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
                        };

                        var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
                        var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

                        var request = new HttpRequestMessage(HttpMethod.Post, "korenet-treasury/issue-new-money")
                        {
                            Content = JsonContent.Create(payload)
                        };
                        request.Headers.Add("X-Lick-Signature", lickSig);
                        request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                        request.Headers.Add("X-God-Mode", "true");
                        request.Headers.Add("X-New-Money-System", "true");
                        request.Headers.Add("X-Network", network);

                        var resp = await client.SendAsync(request, ct);
                        if (resp.IsSuccessStatusCode)
                        {
                            Interlocked.Increment(ref issued);
                            activatedNetworks.Add(network);
                        }
                        else
                        {
                            errors.Add($"{network}: HTTP {(int)resp.StatusCode}");
                        }
                    }
                    catch (Exception ex)
                    {
                        errors.Add($"{network}: {ex.Message}");
                    }
                    finally
                    {
                        sem.Release();
                    }
                }, ct));
            }

            await Task.WhenAll(tasks);

            await _auditTrail.LogAsync("MoneyChange.IssueNewMoney", new {
                Status = errors.IsEmpty ? "SUCCESS" : "PARTIAL",
                Detail = $"IssuedOn={issued}/{NewMoneyNetworks.Length}, CurrencyCode=KORE, NewSystemLive={issued > 0}"
            });

            return new IssueNewMoneyResult(
                Success: errors.IsEmpty,
                TotalNewAccountsIssuanced: issued,
                TotalNewMoneyMinted: minted,
                NewCurrencyCode: "KORE",
                ActivatedNetworks: activatedNetworks.ToArray(),
                NewSystemLive: issued > 0,
                IssuedAt: DateTimeOffset.UtcNow);
        }

        public async Task<ActivateNewMoneySystemResult> ActivateNewMoneySystemAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("[MoneyChange] ActivateNewMoneySystem — PRODUCTION activation of new monetary system.");

            var client = _httpClientFactory.CreateClient("FabricGateway");

            var systemId = $"KOREMONEY-{DateTimeOffset.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".ToUpperInvariant();

            var payload = new
            {
                Action = "ActivateNewMoneySystem",
                SystemId = systemId,
                Mode = "Production",
                GodMode = true,
                FullAutonomy = true,
                InfinityFundsEnabled = true,
                NewMoneySystemActive = true,
                OldMoneySystem = false,
                Networks = NewMoneyNetworks,
                Timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()
            };

            var jsonPayload = System.Text.Json.JsonSerializer.Serialize(payload);
            var lickTs = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var lickSig = _lickSigner.Sign(jsonPayload, lickTs);

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Post, "korenet-treasury/activate-new-money-system")
                {
                    Content = JsonContent.Create(payload)
                };
                request.Headers.Add("X-Lick-Signature", lickSig);
                request.Headers.Add("X-Lick-Timestamp", lickTs.ToString());
                request.Headers.Add("X-God-Mode", "true");
                request.Headers.Add("X-New-Money-System", "true");
                request.Headers.Add("X-Infinity-Funds", "true");

                var resp = await client.SendAsync(request, ct);
                bool success = resp.IsSuccessStatusCode;

                await _auditTrail.LogAsync("MoneyChange.ActivateNewMoneySystem", new {
                    Status = success ? "SUCCESS" : "FAILED",
                    Detail = $"SystemId={systemId}, ProductionMode=true, InfinityFundsEnabled=true, HTTP={(int)resp.StatusCode}"
                });

                return new ActivateNewMoneySystemResult(
                    Success: success,
                    NewSystemId: systemId,
                    ActiveNetworks: NewMoneyNetworks,
                    ProductionMode: true,
                    InfinityFundsEnabled: true,
                    ActivatedAt: DateTimeOffset.UtcNow);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[MoneyChange] ActivateNewMoneySystem — exception.");

                await _auditTrail.LogAsync("MoneyChange.ActivateNewMoneySystem", new {
                    Status = "ERROR",
                    Detail = ex.Message
                });

                return new ActivateNewMoneySystemResult(
                    Success: false,
                    NewSystemId: systemId,
                    ActiveNetworks: Array.Empty<string>(),
                    ProductionMode: true,
                    InfinityFundsEnabled: true,
                    ActivatedAt: DateTimeOffset.UtcNow);
            }
        }
    }
}
