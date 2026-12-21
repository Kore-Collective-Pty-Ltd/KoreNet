using SovereignDomains.Module.Data;

namespace SovereignDomains.Module.Services;

/// <summary>Record persisted per tenant identity.</summary>
public sealed record TenantIdentityRecord(
    Guid TenantId, string Code, string DisplayName, string Region,
    string Status, string? EntraTenantId, DateTimeOffset CreatedUtc);

/// <summary>
/// Tenant identity registry — canonical record of provisioned tenants, their
/// Entra binding and lifecycle status. Persists to sovereign Azure SQL.
/// </summary>
public sealed class TenantRegistryService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'tenant_identity') EXEC('CREATE SCHEMA tenant_identity');
        IF OBJECT_ID(N'tenant_identity.tenants') IS NULL CREATE TABLE tenant_identity.tenants(
            tenant_id uniqueidentifier PRIMARY KEY,
            code nvarchar(max) NOT NULL UNIQUE,
            display_name nvarchar(max) NOT NULL,
            region nvarchar(max) NOT NULL,
            status nvarchar(max) NOT NULL DEFAULT 'active',
            entra_tenant_id nvarchar(max) NULL,
            created_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public TenantRegistryService(SovereignDb db) => _db = db;

    public async Task<List<TenantIdentityRecord>> ListAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("tenant_identity", Ddl, ct);
        var rows = await _db.QueryAsync(
            "SELECT tenant_id,code,display_name,region,status,entra_tenant_id,created_utc FROM tenant_identity.tenants ORDER BY code", ct);
        return rows.Select(Map).ToList();
    }

    public async Task<TenantIdentityRecord?> GetAsync(string code, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("tenant_identity", Ddl, ct);
        var rows = await _db.QueryAsync(
            "SELECT tenant_id,code,display_name,region,status,entra_tenant_id,created_utc FROM tenant_identity.tenants WHERE code=@code",
            ct, ("code", code));
        return rows.Select(Map).FirstOrDefault();
    }

    public async Task<TenantIdentityRecord> RegisterAsync(
        string code, string displayName, string region, string? entraTenantId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(code) || code.Length > 64)
            throw new ArgumentException("tenant code required (<=64 chars)");
        await _db.EnsureSchemaAsync("tenant_identity", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            @"INSERT INTO tenant_identity.tenants(tenant_id,code,display_name,region,entra_tenant_id)
              VALUES(@id,@code,@name,@region,@entra)",
            ct, ("id", id), ("code", code), ("name", displayName), ("region", region), ("entra", entraTenantId));
        return new TenantIdentityRecord(id, code, displayName, region, "active", entraTenantId, DateTimeOffset.UtcNow);
    }

    public async Task<bool> SetStatusAsync(string code, string status, CancellationToken ct)
    {
        if (status is not ("active" or "suspended" or "decommissioned"))
            throw new ArgumentException("invalid status");
        await _db.EnsureSchemaAsync("tenant_identity", Ddl, ct);
        return await _db.ExecuteAsync(
            "UPDATE tenant_identity.tenants SET status=@s WHERE code=@c", ct, ("s", status), ("c", code)) > 0;
    }

    private static TenantIdentityRecord Map(Dictionary<string, object?> r) => new(
        (Guid)r["tenant_id"]!, (string)r["code"]!, (string)r["display_name"]!, (string)r["region"]!,
        (string)r["status"]!, r["entra_tenant_id"] as string, (DateTimeOffset)r["created_utc"]!);
}

/// <summary>
/// Fleet unification service — rolls the registered service inventory,
/// deployment state and health posture into a single view.
/// </summary>
public sealed class FleetUnifyService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'unify') EXEC('CREATE SCHEMA unify');
        IF OBJECT_ID(N'unify.services') IS NULL CREATE TABLE unify.services(
            service nvarchar(max) PRIMARY KEY,
            namespace nvarchar(max) NOT NULL,
            domain nvarchar(max) NOT NULL,
            owner_agent nvarchar(max) NULL,
            posture nvarchar(max) NOT NULL DEFAULT 'unknown',
            updated_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public FleetUnifyService(SovereignDb db) => _db = db;

    public async Task<object> MeshAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("unify", Ddl, ct);
        var rows = await _db.QueryAsync(
            "SELECT service,namespace,domain,owner_agent,posture,updated_utc FROM unify.services ORDER BY domain,service", ct);
        var domains = rows.GroupBy(r => (string)r["domain"]!)
            .Select(g => new { domain = g.Key, services = g.Count() })
            .OrderBy(d => d.domain);
        return new { generatedUtc = DateTimeOffset.UtcNow, serviceCount = rows.Count, domains, services = rows };
    }

    public async Task UpsertAsync(string service, string ns, string domain, string? owner, string posture, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("unify", Ddl, ct);
        await _db.ExecuteAsync(
            @"MERGE unify.services WITH (HOLDLOCK) AS T
                    USING (SELECT @s AS service) S ON T.service = S.service
                    WHEN MATCHED THEN UPDATE SET namespace=@n, domain=@d, owner_agent=@o, posture=@p, updated_utc=SYSUTCDATETIME()
                    WHEN NOT MATCHED THEN INSERT (service,namespace,domain,owner_agent,posture) VALUES (@s,@n,@d,@o,@p);",
            ct, ("s", service), ("n", ns), ("d", domain), ("o", owner), ("p", posture));
    }
}

/// <summary>
/// Executive HQ intelligence — aggregates posture, incident and settlement
/// signals into the command-centre summary.
/// </summary>
public sealed class KoreHqService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'korehq') EXEC('CREATE SCHEMA korehq');
        IF OBJECT_ID(N'korehq.signals') IS NULL CREATE TABLE korehq.signals(
            signal_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            kind nvarchar(max) NOT NULL,
            severity nvarchar(max) NOT NULL,
            title nvarchar(max) NOT NULL,
            detail nvarchar(max) NOT NULL DEFAULT '{}',
            raised_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public KoreHqService(SovereignDb db) => _db = db;

    public async Task<object> SummaryAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("korehq", Ddl, ct);
        var rows = await _db.QueryAsync(
            "SELECT kind,severity,count(*) AS n FROM korehq.signals GROUP BY kind,severity", ct);
        var open = await _db.QueryAsync(
            "SELECT signal_id,kind,severity,title,raised_utc FROM korehq.signals WHERE severity IN ('HIGH','CRITICAL') ORDER BY raised_utc DESC OFFSET 0 ROWS FETCH NEXT 25 ROWS ONLY", ct);
        return new { generatedUtc = DateTimeOffset.UtcNow, byKind = rows, criticalSignals = open };
    }

    public async Task<long> RaiseSignalAsync(string kind, string severity, string title, string? detailJson, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("korehq", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"INSERT INTO korehq.signals(kind,severity,title,detail) VALUES(@k,@s,@t,@d) OUTPUT INSERTED.signal_id",
            ct, ("k", kind), ("s", severity), ("t", title), ("d", detailJson ?? "{}"));
        return Convert.ToInt64(rows[0]["signal_id"]);
    }
}

/// <summary>
/// ISDO — instrument & settlement disclosure office registry. Tracks issued
/// instruments, disclosure state and annex filings.
/// </summary>
public sealed class IsdoRegistryService
{
    private const string Ddl = @"
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'isdo') EXEC('CREATE SCHEMA isdo');
        IF OBJECT_ID(N'isdo.instruments') IS NULL CREATE TABLE isdo.instruments(
            instrument_id uniqueidentifier PRIMARY KEY,
            isin nvarchar(max) NULL,
            kind nvarchar(max) NOT NULL,
            issuer nvarchar(max) NOT NULL,
            nominal numeric(38,6) NOT NULL,
            currency char(3) NOT NULL,
            disclosure_state nvarchar(max) NOT NULL DEFAULT 'draft',
            filed_utc datetime2 NOT NULL DEFAULT SYSUTCDATETIME());";

    private readonly SovereignDb _db;
    public IsdoRegistryService(SovereignDb db) => _db = db;

    public async Task<List<Dictionary<string, object?>>> ListAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("isdo", Ddl, ct);
        return await _db.QueryAsync("SELECT * FROM isdo.instruments ORDER BY filed_utc DESC", ct);
    }

    public async Task<Guid> FileAsync(string? isin, string kind, string issuer, decimal nominal, string currency, CancellationToken ct)
    {
        if (currency.Length != 3) throw new ArgumentException("currency must be ISO-4217");
        if (nominal <= 0) throw new ArgumentException("nominal must be positive");
        await _db.EnsureSchemaAsync("isdo", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            "INSERT INTO isdo.instruments(instrument_id,isin,kind,issuer,nominal,currency) VALUES(@id,@i,@k,@s,@n,@c)",
            ct, ("id", id), ("i", isin), ("k", kind), ("s", issuer), ("n", nominal), ("c", currency.ToUpperInvariant()));
        return id;
    }

    public async Task<bool> TransitionAsync(Guid id, string state, CancellationToken ct)
    {
        var allowed = new[] { "draft", "disclosed", "settled", "withdrawn" };
        if (!allowed.Contains(state)) throw new ArgumentException("invalid disclosure state");
        await _db.EnsureSchemaAsync("isdo", Ddl, ct);
        return await _db.ExecuteAsync(
            "UPDATE isdo.instruments SET disclosure_state=@s WHERE instrument_id=@id", ct, ("s", state), ("id", id)) > 0;
    }
}
