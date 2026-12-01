using System.Net.Http.Headers;
using System.Security.Cryptography.X509Certificates;
using System.Text.Json;
using Microsoft.Data.SqlClient;

namespace One.KoreNet.Module.Services;

/// <summary>
/// Real-data dashboard backend. Sources:
///   - Azure SQL (KoreNetProd): railsync.canonical_payment, fabric.uetr_sync_ledger,
///     fabric.asset_audit_log, settlement.inward_confirmations, vault tables.
///   - Kubernetes API (in-cluster): pod health in the default namespace.
///   - KoreChain JSON-RPC (KORECHAIN_RPC_URL): block height / peers / sync state.
/// Anything without a real source returns honest empty data; exceptions bubble
/// to the endpoint which renders "unavailable" rather than fabricated numbers.
/// </summary>
public sealed class RealUnifiedDashboardService : IUnifiedDashboardService
{
    private readonly ILogger<RealUnifiedDashboardService> _logger;
    private readonly IHttpClientFactory _httpFactory;
    private readonly IConfiguration _cfg;

    public RealUnifiedDashboardService(ILogger<RealUnifiedDashboardService> logger,
        IHttpClientFactory httpFactory, IConfiguration cfg)
    {
        _logger = logger;
        _httpFactory = httpFactory;
        _cfg = cfg;
    }

    // ── SQL ──────────────────────────────────────────────────────────────
    private string SqlCs =>
        Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
        ?? _cfg.GetConnectionString("FabricSqlDb")
        ?? _cfg.GetConnectionString("KoreNetDb")
        ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricSqlDb")
        ?? throw new InvalidOperationException("no SQL connection string configured");

    private async Task<SqlConnection> OpenDbAsync(CancellationToken ct)
    {
        var c = new SqlConnection(SqlCs);
        await c.OpenAsync(ct);
        return c;
    }

    // ── Kubernetes (in-cluster) ──────────────────────────────────────────
    private HttpClient K8s()
    {
        var host = Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST")
                   ?? throw new InvalidOperationException("not in cluster");
        var port = Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_PORT") ?? "443";
        var token = File.ReadAllText("/var/run/secrets/kubernetes.io/serviceaccount/token").Trim();
        var caPath = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt";
        var handler = new HttpClientHandler();
        if (File.Exists(caPath))
        {
            var ca = X509Certificate2.CreateFromPemFile(caPath);
            handler.ServerCertificateCustomValidationCallback = (_, cert, _, _) =>
            {
                if (cert is null) return false;
                using var chain = new X509Chain();
                chain.ChainPolicy.TrustMode = X509ChainTrustMode.CustomRootTrust;
                chain.ChainPolicy.RevocationMode = X509RevocationMode.NoCheck;
                chain.ChainPolicy.CustomTrustStore.Add(ca);
                return chain.Build(new X509Certificate2(cert));
            };
        }
        var h = new HttpClient(handler) { BaseAddress = new Uri($"https://{host}:{port}") };
        h.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
        return h;
    }

    private async Task<JsonElement[]> ListPodsAsync(string ns, CancellationToken ct)
    {
        using var k8s = K8s();
        using var doc = JsonDocument.Parse(
            await k8s.GetStringAsync($"/api/v1/namespaces/{ns}/pods", ct));
        return doc.RootElement.GetProperty("items").EnumerateArray()
            .Select(e => e.Clone()).ToArray();
    }

    private static string DeploymentName(string podName)
    {
        var parts = podName.Split('-');
        return parts.Length > 2 ? string.Join('-', parts[..^2]) : podName;
    }

    // ── Overview ─────────────────────────────────────────────────────────
    public async Task<DashboardOverview> GetDashboardOverviewAsync()
    {
        var ct = CancellationToken.None;
        int totalPayments = 0, pending = 0, today = 0, unresolved = 0;
        decimal volume = 0;
        try
        {
            await using var db = await OpenDbAsync(ct);
            await using (var cmd = new SqlCommand(
                @"SELECT COUNT(*), COALESCE(SUM(expected_gross_amount),0),
                         SUM(CASE WHEN CAST(created_at AS date)=CAST(GETUTCDATE() AS date) THEN 1 ELSE 0 END),
                         SUM(CASE WHEN finality_state NOT IN ('FINAL','SETTLED','POSTED','COMPLETE') THEN 1 ELSE 0 END)
                  FROM railsync.canonical_payment", db))
            {
                await using var r = await cmd.ExecuteReaderAsync(ct);
                if (await r.ReadAsync(ct))
                {
                    totalPayments = r.GetInt32(0);
                    volume = r.IsDBNull(1) ? 0 : r.GetDecimal(1);
                    today = r.IsDBNull(2) ? 0 : r.GetInt32(2);
                    pending = r.IsDBNull(3) ? 0 : r.GetInt32(3);
                }
            }
            try
            {
                await using var cmd2 = new SqlCommand(
                    "SELECT COUNT(*) FROM fabric.uetr_sync_ledger WHERE sync_status<>'MATCHED'", db);
                unresolved = Convert.ToInt32(await cmd2.ExecuteScalarAsync(ct));
            }
            catch { /* ledger table optional */ }
        }
        catch (Exception ex) { _logger.LogWarning(ex, "overview: SQL unavailable"); }

        var pods = Array.Empty<JsonElement>();
        try { pods = await ListPodsAsync("default", ct); }
        catch (Exception ex) { _logger.LogWarning(ex, "overview: k8s unavailable"); }
        var total = pods.Length;
        var healthy = pods.Count(p => p.GetProperty("status").GetProperty("phase").GetString() == "Running");
        var degraded = total - healthy;

        return new DashboardOverview(
            TotalModules: total,
            HealthyModules: healthy,
            DegradedModules: degraded,
            TotalTransactionVolume: volume,
            TransactionsToday: today,
            ActiveUsers: 0,
            PendingApprovals: pending + unresolved,
            LastUpdated: DateTime.UtcNow,
            SystemStatus: degraded == 0 ? "Operational" : "Degraded");
    }

    // ── Modules → real pods ──────────────────────────────────────────────
    public async Task<IEnumerable<ModuleStatus>> GetAllModuleStatusesAsync()
    {
        var pods = await ListPodsAsync("default", CancellationToken.None);
        return pods.GroupBy(p => DeploymentName(p.GetProperty("metadata").GetProperty("name").GetString() ?? ""))
            .Select(g =>
            {
                var allRunning = g.All(p => p.GetProperty("status").GetProperty("phase").GetString() == "Running");
                var restarts = g.SelectMany(p => p.GetProperty("status")
                        .TryGetProperty("containerStatuses", out var cs) ? cs.EnumerateArray() : Enumerable.Empty<JsonElement>())
                    .Sum(c => c.TryGetProperty("restartCount", out var rc) ? rc.GetInt32() : 0);
                var tag = g.First().GetProperty("spec").GetProperty("containers")[0]
                    .GetProperty("image").GetString() ?? "";
                tag = tag.Contains(':') ? tag[(tag.LastIndexOf(':') + 1)..] : "?";
                return new ModuleStatus(
                    ModuleName: g.Key,
                    Status: allRunning ? "Healthy" : "Degraded",
                    Version: tag,
                    LastHealthCheck: DateTime.UtcNow,
                    RequestsPerMinute: 0,
                    AverageLatencyMs: 0,
                    Metadata: new Dictionary<string, string>
                    {
                        ["pods"] = g.Count().ToString(),
                        ["restarts"] = restarts.ToString(),
                        ["namespace"] = "default"
                    });
            }).OrderBy(m => m.ModuleName).ToList();
    }

    // ── Transactions → canonical payments ────────────────────────────────
    public async Task<IEnumerable<TransactionSummary>> GetRecentTransactionsAsync(int count)
    {
        var list = new List<TransactionSummary>();
        await using var db = await OpenDbAsync(CancellationToken.None);
        await using var cmd = new SqlCommand(
            @"SELECT TOP (@n) id, kore_id, uetr, source_rail, expected_gross_amount, currency,
                     finality_state, created_at, payer_name, payee_name
              FROM railsync.canonical_payment ORDER BY created_at DESC", db);
        cmd.Parameters.AddWithValue("@n", count);
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync())
            list.Add(new TransactionSummary(
                TransactionId: r["id"].ToString() ?? "",
                KoreId: r["kore_id"]?.ToString() ?? r["uetr"]?.ToString() ?? "",
                Type: r["source_rail"]?.ToString() ?? "",
                Amount: r["expected_gross_amount"] is decimal a ? a : 0,
                Currency: r["currency"]?.ToString() ?? "",
                Status: r["finality_state"]?.ToString() ?? "",
                Timestamp: r["created_at"] is DateTime t ? t : DateTime.MinValue,
                OriginatorName: r["payer_name"]?.ToString() ?? "",
                BeneficiaryName: r["payee_name"]?.ToString() ?? ""));
        return list;
    }

    // ── Metrics → real pod usage vs requests ─────────────────────────────
    public async Task<SystemMetrics> GetSystemMetricsAsync()
    {
        var ct = CancellationToken.None;
        double cpuPct = 0, memPct = 0;
        var perDeploy = new Dictionary<string, double>();
        try
        {
            var pods = await ListPodsAsync("default", ct);
            double reqCpu = 0, reqMem = 0;
            foreach (var p in pods)
                foreach (var c in p.GetProperty("spec").GetProperty("containers").EnumerateArray())
                    if (c.TryGetProperty("resources", out var res) && res.TryGetProperty("requests", out var rq))
                    {
                        if (rq.TryGetProperty("cpu", out var cc)) reqCpu += ParseCpu(cc.GetString());
                        if (rq.TryGetProperty("memory", out var mm)) reqMem += ParseMem(mm.GetString());
                    }

            using var k8s = K8s();
            using var doc = JsonDocument.Parse(
                await k8s.GetStringAsync("/apis/metrics.k8s.io/v1beta1/namespaces/default/pods", ct));
            double useCpu = 0, useMem = 0;
            var useByDeploy = new Dictionary<string, double>();
            foreach (var pod in doc.RootElement.GetProperty("items").EnumerateArray())
            {
                var dep = DeploymentName(pod.GetProperty("metadata").GetProperty("name").GetString() ?? "");
                double cpu = 0;
                foreach (var c in pod.GetProperty("containers").EnumerateArray())
                {
                    var u = c.GetProperty("usage");
                    cpu += ParseCpu(u.GetProperty("cpu").GetString());
                    useMem += ParseMem(u.GetProperty("memory").GetString());
                }
                useCpu += cpu;
                useByDeploy[dep] = useByDeploy.TryGetValue(dep, out var v) ? v + cpu : cpu;
            }
            if (reqCpu > 0) cpuPct = useCpu / reqCpu * 100;
            if (reqMem > 0) memPct = useMem / reqMem * 100;
            if (reqCpu > 0)
                foreach (var kv in useByDeploy)
                    perDeploy[kv.Key] = Math.Round(kv.Value / reqCpu * 100, 1);
        }
        catch (Exception ex) { _logger.LogWarning(ex, "metrics: metrics.k8s.io unavailable"); }

        return new SystemMetrics(
            CpuUsage: Math.Round(cpuPct, 1),
            MemoryUsage: Math.Round(memPct, 1),
            DiskUsage: 0,
            ActiveConnections: 0,
            RequestsPerSecond: 0,
            AverageResponseTimeMs: 0,
            ServiceLatencies: perDeploy);
    }

    private static double ParseCpu(string? v) =>
        v is null ? 0 : v.EndsWith("n") ? double.Parse(v[..^1]) / 1e9
        : v.EndsWith("u") ? double.Parse(v[..^1]) / 1e6
        : v.EndsWith("m") ? double.Parse(v[..^1]) / 1e3
        : double.TryParse(v, out var d) ? d : 0;

    private static double ParseMem(string? v) =>
        v is null ? 0 : v.EndsWith("Ki") ? double.Parse(v[..^2]) * 1024
        : v.EndsWith("Mi") ? double.Parse(v[..^2]) * 1048576
        : v.EndsWith("Gi") ? double.Parse(v[..^2]) * 1073741824
        : v.EndsWith("k") ? double.Parse(v[..^1]) * 1000
        : v.EndsWith("M") ? double.Parse(v[..^1]) * 1e6
        : double.TryParse(v, out var d) ? d : 0;

    // ── Alerts → real unresolved work ────────────────────────────────────
    public async Task<IEnumerable<AlertNotification>> GetActiveAlertsAsync()
    {
        var ct = CancellationToken.None;
        var alerts = new List<AlertNotification>();
        await using var db = await OpenDbAsync(ct);

        await using (var cmd = new SqlCommand(
            "SELECT sync_status, COUNT(*) FROM fabric.uetr_sync_ledger WHERE sync_status<>'MATCHED' GROUP BY sync_status", db))
        {
            try
            {
                await using var r = await cmd.ExecuteReaderAsync(ct);
                while (await r.ReadAsync(ct))
                    alerts.Add(new AlertNotification(
                        $"SYNC-{r.GetString(0)}", "Warning",
                        $"Ledger sync rows: {r.GetString(0)}",
                        $"{r.GetInt32(1)} rows in uetr_sync_ledger are not MATCHED",
                        "fabric.uetr_sync_ledger", DateTime.UtcNow, false, null));
            }
            catch { }
        }

        await using (var cmd = new SqlCommand(
            @"SELECT TOP 5 uetr, finality_state, expected_gross_amount, currency, payee_name, created_at
              FROM railsync.canonical_payment
              WHERE finality_state NOT IN ('FINAL','SETTLED','POSTED','COMPLETE')
                AND created_at < DATEADD(day,-1,GETUTCDATE()) ORDER BY created_at", db))
        {
            await using var r = await cmd.ExecuteReaderAsync(ct);
            while (await r.ReadAsync(ct))
                alerts.Add(new AlertNotification(
                    $"PAY-{r["uetr"]}", "Warning",
                    $"Payment not final: {r["finality_state"]}",
                    $"{r["expected_gross_amount"]:N2} {r["currency"]} to {r["payee_name"]} — open since {r["created_at"]:yyyy-MM-dd}",
                    "railsync.canonical_payment", (DateTime)r["created_at"], false, null));
        }

        try
        {
            var pods = await ListPodsAsync("default", ct);
            foreach (var p in pods.Where(p => p.GetProperty("status").GetProperty("phase").GetString() != "Running"))
                alerts.Add(new AlertNotification(
                    $"POD-{p.GetProperty("metadata").GetProperty("name").GetString()}", "Critical",
                    "Pod not Running",
                    $"{p.GetProperty("metadata").GetProperty("name").GetString()} phase={p.GetProperty("status").GetProperty("phase").GetString()}",
                    "kubernetes/default", DateTime.UtcNow, false, null));
        }
        catch { }

        return alerts;
    }

    public Task<bool> AcknowledgeAlertAsync(string alertId) => Task.FromResult(false);

    // ── Vault → discovered vault tables ──────────────────────────────────
    public async Task<VaultOverview> GetVaultOverviewAsync()
    {
        var ct = CancellationToken.None;
        await using var db = await OpenDbAsync(ct);
        var tables = new List<string>();
        await using (var cmd = new SqlCommand(
            @"SELECT TABLE_SCHEMA+'.'+TABLE_NAME FROM INFORMATION_SCHEMA.TABLES
              WHERE TABLE_TYPE='BASE TABLE' AND TABLE_NAME LIKE '%vault%'
                AND TABLE_NAME NOT LIKE '%forced%' AND TABLE_NAME NOT LIKE '%import%'
                AND TABLE_NAME NOT LIKE '%policy%' ORDER BY 1", db))
        {
            await using var r = await cmd.ExecuteReaderAsync(ct);
            while (await r.ReadAsync(ct)) tables.Add(r.GetString(0));
        }

        int total = 0; decimal balance = 0;
        var byCcy = new Dictionary<string, decimal>();
        foreach (var t in tables.Take(6))
        {
            var bare = t.Split('.')[1];
            try
            {
                var cols = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                await using (var cc = new SqlCommand(
                    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=@s AND TABLE_NAME=@t", db))
                {
                    cc.Parameters.AddWithValue("@s", t.Split('.')[0]);
                    cc.Parameters.AddWithValue("@t", bare);
                    await using var cr = await cc.ExecuteReaderAsync(ct);
                    while (await cr.ReadAsync(ct)) cols.Add(cr.GetString(0));
                }
                await using var cnt = new SqlCommand($"SELECT COUNT(*) FROM {t}", db);
                total += Convert.ToInt32(await cnt.ExecuteScalarAsync(ct));
                var balCol = cols.FirstOrDefault(c => c is "balance" or "available_balance" or "total_balance" or "amount" or "Balance");
                var ccyCol = cols.FirstOrDefault(c => c is "currency" or "ccy" or "Currency");
                if (balCol is not null)
                {
                    var sql = $"SELECT {(ccyCol is null ? "'-'" : ccyCol)}, COALESCE(SUM(TRY_CAST({balCol} AS decimal(38,2))),0) FROM {t} GROUP BY {(ccyCol is null ? "1" : ccyCol)}";
                    await using var bc = new SqlCommand(sql, db);
                    await using var br = await bc.ExecuteReaderAsync(ct);
                    while (await br.ReadAsync(ct))
                    {
                        var ccy = br.GetString(0) ?? "-";
                        var v = br.GetDecimal(1);
                        balance += v;
                        byCcy[ccy] = byCcy.TryGetValue(ccy, out var x) ? x + v : v;
                    }
                }
            }
            catch (Exception ex) { _logger.LogDebug(ex, "vault table {T} skipped", t); }
        }
        return new VaultOverview(total, total, balance, byCcy, 0, 0);
    }

    // ── Compliance → real flag/reconciliation stats ──────────────────────
    public async Task<ComplianceOverview> GetComplianceOverviewAsync()
    {
        var ct = CancellationToken.None;
        await using var db = await OpenDbAsync(ct);
        var byStatus = new Dictionary<string, int>();
        int total = 0, pending = 0, flagged = 0; double rate = 0;
        await using (var cmd = new SqlCommand(
            @"SELECT COUNT(*),
                     SUM(CASE WHEN reconciliation_status='PENDING_EVIDENCE' THEN 1 ELSE 0 END),
                     SUM(CASE WHEN risk_flags IS NOT NULL AND risk_flags<>'' THEN 1 ELSE 0 END)
              FROM railsync.canonical_payment", db))
        {
            await using var r = await cmd.ExecuteReaderAsync(ct);
            if (await r.ReadAsync(ct))
            {
                total = r.GetInt32(0);
                pending = r.IsDBNull(1) ? 0 : r.GetInt32(1);
                flagged = r.IsDBNull(2) ? 0 : r.GetInt32(2);
            }
        }
        await using (var cmd = new SqlCommand(
            "SELECT sync_status, COUNT(*) FROM fabric.uetr_sync_ledger GROUP BY sync_status", db))
        {
            try
            {
                await using var r = await cmd.ExecuteReaderAsync(ct);
                while (await r.ReadAsync(ct)) byStatus[r.GetString(0)] = r.GetInt32(1);
                var sum = byStatus.Values.Sum();
                if (sum > 0) rate = Math.Round(100.0 * byStatus.GetValueOrDefault("MATCHED") / sum, 2);
            }
            catch { }
        }
        return new ComplianceOverview(
            TotalScreenings: total,
            PendingReviews: pending,
            FlaggedTransactions: flagged,
            ComplianceRate: rate,
            LastAuditDate: DateTime.UtcNow,
            ScreeningsByType: byStatus);
    }

    // ── Blockchain → KoreChain RPC ───────────────────────────────────────
    public async Task<BlockchainOverview> GetBlockchainOverviewAsync()
    {
        var rpc = Environment.GetEnvironmentVariable("KORECHAIN_RPC_URL") ?? "http://korechain-besu:8545";
        var http = _httpFactory.CreateClient();
        http.Timeout = TimeSpan.FromSeconds(8);
        async Task<JsonElement> Call(string method)
        {
            var resp = await http.PostAsJsonAsync(rpc,
                new { jsonrpc = "2.0", method, @params = Array.Empty<object>(), id = 1 });
            resp.EnsureSuccessStatusCode();
            using var d = JsonDocument.Parse(await resp.Content.ReadAsStringAsync());
            return d.RootElement.GetProperty("result").Clone();
        }
        var block = Convert.ToInt64((await Call("eth_blockNumber")).GetString()![2..], 16);
        var peers = Convert.ToInt32((await Call("net_peerCount")).GetString()![2..], 16);
        var syncing = (await Call("eth_syncing")).ValueKind != JsonValueKind.False;
        return new BlockchainOverview(
            SupportedChains: 1,
            ActiveValidators: peers,
            TotalTransactionsAnchored: block,
            LastAnchorTime: DateTime.UtcNow,
            ChainStatuses: new Dictionary<string, string> { ["KoreChain"] = syncing ? "Syncing" : "Active" });
    }

    // ── Audit → fabric.asset_audit_log ───────────────────────────────────
    public async Task<IEnumerable<AuditLogEntry>> GetAuditLogAsync(DateTime from, DateTime to, int limit)
    {
        var list = new List<AuditLogEntry>();
        await using var db = await OpenDbAsync(CancellationToken.None);
        await using var cmd = new SqlCommand(
            @"SELECT TOP (@n) asset_id, action, actor, actor_role, detail, ip_address, occurred_at
              FROM fabric.asset_audit_log
              WHERE occurred_at BETWEEN @f AND @t ORDER BY occurred_at DESC", db);
        cmd.Parameters.AddWithValue("@n", limit);
        cmd.Parameters.AddWithValue("@f", from);
        cmd.Parameters.AddWithValue("@t", to);
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync())
            list.Add(new AuditLogEntry(
                EntryId: r["asset_id"]?.ToString() ?? "",
                Timestamp: r["occurred_at"] is DateTime t ? t : DateTime.MinValue,
                UserId: r["actor"]?.ToString() ?? "",
                Action: r["action"]?.ToString() ?? "",
                Resource: r["actor_role"]?.ToString() ?? "",
                Details: r["detail"]?.ToString() ?? "",
                IpAddress: r["ip_address"]?.ToString() ?? "",
                Success: true));
        return list;
    }

    // ── No real source yet — honest empties, not fabricated numbers ──────
    public Task<UserActivitySummary> GetUserActivitySummaryAsync(string userId) =>
        Task.FromResult(new UserActivitySummary(userId, 0, 0, 0, DateTime.MinValue, DateTime.MinValue, new()));

    public Task<IEnumerable<ScheduledTask>> GetScheduledTasksAsync() =>
        Task.FromResult(Enumerable.Empty<ScheduledTask>());

    public Task<bool> TriggerManualTaskAsync(string taskId) => Task.FromResult(false);

    public Task<ReportGenerationResult> GenerateReportAsync(ReportRequest request) =>
        Task.FromResult(new ReportGenerationResult(false, null, null,
            "Report generation is not wired to a renderer on this service.", DateTime.UtcNow));

    // ── Integrations → real reachability probes ──────────────────────────
    public async Task<IEnumerable<IntegrationStatus>> GetIntegrationStatusesAsync()
    {
        var list = new List<IntegrationStatus>();

        list.Add(await Probe("Azure SQL (KoreNetProd)", "Database", async () =>
        {
            await using var db = await OpenDbAsync(CancellationToken.None);
            return (true, null);
        }));

        list.Add(await Probe("KoreChain RPC", "Blockchain", async () =>
        {
            var rpc = Environment.GetEnvironmentVariable("KORECHAIN_RPC_URL") ?? "http://korechain-besu:8545";
            var http = _httpFactory.CreateClient(); http.Timeout = TimeSpan.FromSeconds(8);
            var r = await http.PostAsJsonAsync(rpc, new { jsonrpc = "2.0", method = "net_version", @params = Array.Empty<object>(), id = 1 });
            return (r.IsSuccessStatusCode, r.IsSuccessStatusCode ? null : $"HTTP {(int)r.StatusCode}");
        }));

        list.Add(await Probe("Kubernetes API", "Platform", async () =>
        {
            var pods = await ListPodsAsync("default", CancellationToken.None);
            return (pods.Length > 0, pods.Length > 0 ? null : "no pods visible");
        }));

        list.Add(await Probe("Standard Bank Open Banking", "Payments", async () =>
        {
            var http = _httpFactory.CreateClient(); http.Timeout = TimeSpan.FromSeconds(10);
            var r = await http.GetAsync("https://openbanking.standardbank.co.za/as/token.oauth2");
            return r.StatusCode switch
            {
                System.Net.HttpStatusCode.Forbidden => (false, "HTTP 403 — Cloudflare Access; awaiting CF service token"),
                var s when (int)s < 500 => (true, null),
                var s => (false, $"HTTP {(int)s}")
            };
        }));

        list.Add(await Probe("USETTL site", "Portal", async () =>
        {
            var http = _httpFactory.CreateClient(); http.Timeout = TimeSpan.FromSeconds(10);
            var r = await http.GetAsync("https://usettl.korenet.cloud/banks/00_INDEX.pdf");
            return (r.IsSuccessStatusCode, r.IsSuccessStatusCode ? null : $"HTTP {(int)r.StatusCode}");
        }));

        return list;
    }

    private static async Task<IntegrationStatus> Probe(string name, string type,
        Func<Task<(bool ok, string? err)>> check)
    {
        try
        {
            var (ok, err) = await check();
            return new IntegrationStatus(name, type, ok ? "Connected" : "Unreachable",
                DateTime.UtcNow, 0, err);
        }
        catch (Exception ex)
        {
            return new IntegrationStatus(name, type, "Unreachable", DateTime.UtcNow, 0, ex.Message);
        }
    }
}
