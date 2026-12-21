using System.Text.Json;
using SovereignDomains.Module.Data;

namespace SovereignDomains.Module.Services;

/// <summary>
/// KorePayX — payment instruction intake and status ledger for the PayX rail.
/// Intake is recorded only; execution is always downstream through the gated
/// payment rails — this service never moves money.
/// </summary>
public sealed class KorePayXService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'korepayx') EXEC('CREATE SCHEMA korepayx');
        IF OBJECT_ID(N'korepayx.instructions') IS NULL CREATE TABLE korepayx.instructions(
            instruction_id uniqueidentifier PRIMARY KEY,
            debtor_ref nvarchar(max) NOT NULL,
            creditor_ref nvarchar(max) NOT NULL,
            amount numeric(38,6) NOT NULL,
            currency char(3) NOT NULL,
            status nvarchar(max) NOT NULL DEFAULT 'received',
            end_to_end_id nvarchar(max) NOT NULL,
            received_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public KorePayXService(SovereignDb db) => _db = db;

    public async Task<Guid> ReceiveAsync(string debtor, string creditor, decimal amount,
        string currency, string endToEndId, CancellationToken ct)
    {
        if (amount <= 0) throw new ArgumentException("amount must be positive");
        if (currency.Length != 3) throw new ArgumentException("currency must be ISO-4217");
        await _db.EnsureSchemaAsync("korepayx", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            @"INSERT INTO korepayx.instructions(instruction_id,debtor_ref,creditor_ref,amount,currency,end_to_end_id)
              VALUES(@i,@d,@c,@a,@cu,@e)",
            ct, ("i", id), ("d", debtor), ("c", creditor), ("a", amount),
                ("cu", currency.ToUpperInvariant()), ("e", endToEndId));
        return id;
    }

    public async Task<Dictionary<string, object?>?> StatusAsync(Guid id, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("korepayx", Ddl, ct);
        var rows = await _db.QueryAsync("SELECT * FROM korepayx.instructions WHERE instruction_id=@i", ct, ("i", id));
        return rows.FirstOrDefault();
    }

    public async Task<bool> TransitionAsync(Guid id, string status, CancellationToken ct)
    {
        var allowed = new[] { "received", "validated", "queued", "rejected" };
        if (!allowed.Contains(status)) throw new ArgumentException("invalid status");
        await _db.EnsureSchemaAsync("korepayx", Ddl, ct);
        return await _db.ExecuteAsync(
            "UPDATE korepayx.instructions SET status=@s WHERE instruction_id=@i", ct, ("s", status), ("i", id)) > 0;
    }
}

/// <summary>
/// Sahara corridor — north-African corridor registry with route segments and
/// rail bindings.
/// </summary>
public sealed class SaharaCorridorService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'sahara') EXEC('CREATE SCHEMA sahara');
        IF OBJECT_ID(N'sahara.routes') IS NULL CREATE TABLE sahara.routes(
            route_id uniqueidentifier PRIMARY KEY,
            corridor nvarchar(max) NOT NULL,
            origin nvarchar(max) NOT NULL,
            destination nvarchar(max) NOT NULL,
            rails nvarchar(max)[] NOT NULL DEFAULT '{}',
            active bit NOT NULL DEFAULT true,
            opened_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public SaharaCorridorService(SovereignDb db) => _db = db;

    public async Task<Guid> OpenAsync(string corridor, string origin, string destination, string[] rails, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("sahara", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            "INSERT INTO sahara.routes(route_id,corridor,origin,destination,rails) VALUES(@i,@c,@o,@d,@r)",
            ct, ("i", id), ("c", corridor), ("o", origin), ("d", destination), ("r", rails));
        return id;
    }

    public async Task<List<Dictionary<string, object?>>> ListAsync(string? corridor, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("sahara", Ddl, ct);
        return corridor is null
            ? await _db.QueryAsync("SELECT * FROM sahara.routes ORDER BY corridor", ct)
            : await _db.QueryAsync("SELECT * FROM sahara.routes WHERE corridor=@c", ct, ("c", corridor));
    }
}

/// <summary>
/// SmartCity — telemetry ingest and aggregation for city deployments
/// (traffic, energy, water metrics per site).
/// </summary>
public sealed class SmartCityService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'smartcity') EXEC('CREATE SCHEMA smartcity');
        IF OBJECT_ID(N'smartcity.telemetry') IS NULL CREATE TABLE smartcity.telemetry(
            sample_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            site nvarchar(max) NOT NULL,
            metric nvarchar(max) NOT NULL,
            value numeric(24,6) NOT NULL,
            at_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_smartcity_telemetry_site_metric') CREATE INDEX ix_smartcity_telemetry_site_metric ON smartcity.telemetry(site,metric,at_utc DESC);";

    private readonly SovereignDb _db;
    public SmartCityService(SovereignDb db) => _db = db;

    public async Task IngestAsync(string site, string metric, decimal value, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("smartcity", Ddl, ct);
        await _db.ExecuteAsync(
            "INSERT INTO smartcity.telemetry(site,metric,value) VALUES(@s,@m,@v)",
            ct, ("s", site), ("m", metric), ("v", value));
    }

    public async Task<List<Dictionary<string, object?>>> LatestAsync(string site, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("smartcity", Ddl, ct);
        return await _db.QueryAsync(
            @"SELECT DISTINCT ON (metric) metric,value,at_utc FROM smartcity.telemetry
              WHERE site=@s ORDER BY metric,at_utc DESC", ct, ("s", site));
    }
}

/// <summary>
/// Spot commodity exchange — quote board and order ledger.
/// Orders rest until matched or cancelled.
/// </summary>
public sealed class SpotCommodityService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'spot_commodity') EXEC('CREATE SCHEMA spot_commodity');
        IF OBJECT_ID(N'spot_commodity.orders') IS NULL CREATE TABLE spot_commodity.orders(
            order_id uniqueidentifier PRIMARY KEY,
            commodity nvarchar(max) NOT NULL,
            side nvarchar(max) NOT NULL CHECK (side IN ('bid','ask')),
            quantity numeric(38,6) NOT NULL,
            price numeric(38,6) NOT NULL,
            currency char(3) NOT NULL,
            status nvarchar(max) NOT NULL DEFAULT 'open',
            placed_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public SpotCommodityService(SovereignDb db) => _db = db;

    public async Task<Guid> PlaceAsync(string commodity, string side, decimal quantity,
        decimal price, string currency, CancellationToken ct)
    {
        if (side is not ("bid" or "ask")) throw new ArgumentException("side must be bid|ask");
        if (quantity <= 0 || price <= 0) throw new ArgumentException("quantity/price must be positive");
        await _db.EnsureSchemaAsync("spot_commodity", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            "INSERT INTO spot_commodity.orders(order_id,commodity,side,quantity,price,currency) VALUES(@i,@c,@s,@q,@p,@cu)",
            ct, ("i", id), ("c", commodity), ("s", side), ("q", quantity), ("p", price), ("cu", currency.ToUpperInvariant()));
        return id;
    }

    public async Task<object> BookAsync(string commodity, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("spot_commodity", Ddl, ct);
        var bids = await _db.QueryAsync(
            "SELECT price,sum(quantity) AS qty,count(*) AS orders FROM spot_commodity.orders WHERE commodity=@c AND side='bid' AND status='open' GROUP BY price ORDER BY price DESC", ct, ("c", commodity));
        var asks = await _db.QueryAsync(
            "SELECT price,sum(quantity) AS qty,count(*) AS orders FROM spot_commodity.orders WHERE commodity=@c AND side='ask' AND status='open' GROUP BY price ORDER BY price", ct, ("c", commodity));
        return new { commodity, bids, asks, generatedUtc = DateTimeOffset.UtcNow };
    }

    public async Task<bool> CancelAsync(Guid id, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("spot_commodity", Ddl, ct);
        return await _db.ExecuteAsync(
            "UPDATE spot_commodity.orders SET status='cancelled' WHERE order_id=@i AND status='open'", ct, ("i", id)) > 0;
    }
}

/// <summary>
/// Ethereum node — real JSON-RPC relay to the configured upstream endpoint
/// (ETHEREUM_RPC_URL) plus sync/peer/block probes. Never a fake node:
/// responses come from the upstream client verbatim.
/// </summary>
public sealed class EthereumNodeService
{
    private readonly IHttpClientFactory _http;
    private readonly IConfiguration _config;

    public EthereumNodeService(IHttpClientFactory http, IConfiguration config)
    {
        _http = http;
        _config = config;
    }

    private string Endpoint => _config["ETHEREUM_RPC_URL"]
        ?? _config["Ethereum__RpcUrl"]
        ?? throw new InvalidOperationException("ethereum-rpc-not-configured");

    public async Task<JsonElement> RelayAsync(string method, object?[] @params, CancellationToken ct)
    {
        var client = _http.CreateClient();
        var payload = new { jsonrpc = "2.0", id = 1, method, @params };
        var resp = await client.PostAsJsonAsync(Endpoint, payload, ct);
        resp.EnsureSuccessStatusCode();
        var doc = await resp.Content.ReadFromJsonAsync<JsonDocument>(ct);
        return doc!.RootElement.Clone();
    }

    public async Task<object> StatusAsync(CancellationToken ct)
    {
        var sync = await RelayAsync("eth_syncing", Array.Empty<object>(), ct);
        var peer = await RelayAsync("net_peerCount", Array.Empty<object>(), ct);
        var block = await RelayAsync("eth_blockNumber", Array.Empty<object>(), ct);
        return new
        {
            endpoint = Endpoint,
            syncing = sync.GetProperty("result"),
            peers = peer.GetProperty("result"),
            blockNumber = block.GetProperty("result"),
            queriedUtc = DateTimeOffset.UtcNow,
        };
    }
}

/// <summary>
/// NI 43-101 — mineral project technical report registry (filing, revision,
/// qualified-person attestation).
/// </summary>
public sealed class Form43101Service
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'form_43101') EXEC('CREATE SCHEMA form_43101');
        IF OBJECT_ID(N'form_43101.reports') IS NULL CREATE TABLE form_43101.reports(
            report_id uniqueidentifier PRIMARY KEY,
            project nvarchar(max) NOT NULL,
            revision int NOT NULL DEFAULT 1,
            qualified_person nvarchar(max) NOT NULL,
            effective_date date NOT NULL,
            file_sha256 char(64) NOT NULL,
            filed_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME(),
            UNIQUE(project,revision));";

    private readonly SovereignDb _db;
    public Form43101Service(SovereignDb db) => _db = db;

    public async Task<Guid> FileAsync(string project, int revision, string qualifiedPerson,
        DateOnly effectiveDate, string fileSha256, CancellationToken ct)
    {
        if (fileSha256.Length != 64) throw new ArgumentException("file_sha256 must be a 64-hex digest");
        await _db.EnsureSchemaAsync("form_43101", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            @"INSERT INTO form_43101.reports(report_id,project,revision,qualified_person,effective_date,file_sha256)
              VALUES(@i,@p,@r,@q,@e,@h)",
            ct, ("i", id), ("p", project), ("r", revision), ("q", qualifiedPerson),
                ("e", effectiveDate), ("h", fileSha256.ToLowerInvariant()));
        return id;
    }

    public async Task<List<Dictionary<string, object?>>> ListAsync(string? project, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("form_43101", Ddl, ct);
        return project is null
            ? await _db.QueryAsync("SELECT * FROM form_43101.reports ORDER BY project,revision", ct)
            : await _db.QueryAsync("SELECT * FROM form_43101.reports WHERE project=@p ORDER BY revision", ct, ("p", project));
    }
}

/// <summary>
/// DigitalBridge — digital corridor bridge registry: bridge legs, direction,
/// rail bindings and liveness markers.
/// </summary>
public sealed class DigitalBridgeService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'digitalbridge') EXEC('CREATE SCHEMA digitalbridge');
        IF OBJECT_ID(N'digitalbridge.bridges') IS NULL CREATE TABLE digitalbridge.bridges(
            bridge_id uniqueidentifier PRIMARY KEY,
            corridor nvarchar(max) NOT NULL,
            source_rail nvarchar(max) NOT NULL,
            target_rail nvarchar(max) NOT NULL,
            direction nvarchar(max) NOT NULL DEFAULT 'bidirectional',
            live bit NOT NULL DEFAULT false,
            registered_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public DigitalBridgeService(SovereignDb db) => _db = db;

    public async Task<Guid> RegisterAsync(string corridor, string sourceRail, string targetRail, string direction, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("digitalbridge", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            "INSERT INTO digitalbridge.bridges(bridge_id,corridor,source_rail,target_rail,direction) VALUES(@i,@c,@s,@t,@d)",
            ct, ("i", id), ("c", corridor), ("s", sourceRail), ("t", targetRail), ("d", direction));
        return id;
    }

    public async Task<List<Dictionary<string, object?>>> ListAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("digitalbridge", Ddl, ct);
        return await _db.QueryAsync("SELECT * FROM digitalbridge.bridges ORDER BY corridor", ct);
    }

    public async Task<bool> SetLiveAsync(Guid id, bool live, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("digitalbridge", Ddl, ct);
        return await _db.ExecuteAsync(
            "UPDATE digitalbridge.bridges SET live=@l WHERE bridge_id=@i", ct, ("l", live), ("i", id)) > 0;
    }
}

/// <summary>
/// Grafana dashboard provisioning — dashboard JSON documents stored, versioned
/// and served for Grafana sidecar provisioning (the real provisioning path).
/// </summary>
public sealed class GrafanaDashboardService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'grafana_dashboard') EXEC('CREATE SCHEMA grafana_dashboard');
        IF OBJECT_ID(N'grafana_dashboard.dashboards') IS NULL CREATE TABLE grafana_dashboard.dashboards(
            dashboard_uid nvarchar(max) PRIMARY KEY,
            title nvarchar(max) NOT NULL,
            folder nvarchar(max) NOT NULL DEFAULT 'general',
            body nvarchar(max) NOT NULL,
            revision int NOT NULL DEFAULT 1,
            updated_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public GrafanaDashboardService(SovereignDb db) => _db = db;

    public async Task<int> PublishAsync(string uid, string title, string folder, JsonElement body, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("grafana_dashboard", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"MERGE grafana_dashboard.dashboards WITH (HOLDLOCK) AS T
                    USING (SELECT @u AS dashboard_uid) S ON T.dashboard_uid = S.dashboard_uid
                    WHEN MATCHED THEN UPDATE SET title=@t, folder=@f, body=@b, revision=T.revision+1, updated_utc=SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN INSERT (dashboard_uid,title,folder,body) VALUES (@u,@t,@f,@b)
                    OUTPUT INSERTED.revision;",
            ct, ("u", uid), ("t", title), ("f", folder), ("b", body.GetRawText()));
        return Convert.ToInt32(rows[0]["revision"]);
    }

    public async Task<List<Dictionary<string, object?>>> ListAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("grafana_dashboard", Ddl, ct);
        return await _db.QueryAsync(
            "SELECT dashboard_uid,title,folder,revision,updated_utc FROM grafana_dashboard.dashboards ORDER BY folder,title", ct);
    }

    public async Task<JsonElement?> GetAsync(string uid, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("grafana_dashboard", Ddl, ct);
        var rows = await _db.QueryAsync(
            "SELECT body(max) AS body FROM grafana_dashboard.dashboards WHERE dashboard_uid=@u", ct, ("u", uid));
        return rows.Count == 0 ? null : JsonDocument.Parse((string)rows[0]["body"]!).RootElement.Clone();
    }
}
