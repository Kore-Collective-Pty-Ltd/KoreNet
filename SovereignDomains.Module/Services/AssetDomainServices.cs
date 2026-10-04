using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using SovereignDomains.Module.Data;

namespace SovereignDomains.Module.Services;

/// <summary>
/// Shared real token/asset registry — backs green-bonds, energy-credits,
/// carbon-credits, community-projects-tax, fux-token and gfv-tokens.
/// Each asset class is a first-class row in the registry schema; issuance
/// writes a sha256-bound evidence hash over the canonical record.
/// </summary>
public sealed class TokenRegistryService
{
    private static readonly HashSet<string> Classes = new(StringComparer.Ordinal)
    {
        "green_bond", "energy_credit", "carbon_credit",
        "community_projects_tax", "fux_token", "gfv_token",
    };

    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS asset_registry;
        CREATE TABLE IF NOT EXISTS asset_registry.assets(
            asset_id uuid PRIMARY KEY,
            asset_class text NOT NULL,
            symbol text NOT NULL,
            issuer text NOT NULL,
            quantity numeric(38,6) NOT NULL,
            unit text NOT NULL,
            payload text NOT NULL DEFAULT '{}',
            evidence_sha256 char(64) NOT NULL,
            issued_utc timestamptz NOT NULL DEFAULT now(),
            UNIQUE(asset_class,symbol,issuer));";

    private readonly SovereignDb _db;
    public TokenRegistryService(SovereignDb db) => _db = db;

    private static string Normalise(string assetClass)
    {
        var k = assetClass.Trim().ToLowerInvariant().Replace('-', '_');
        if (!Classes.Contains(k)) throw new ArgumentException($"unknown asset class '{assetClass}'");
        return k;
    }

    public async Task<Guid> IssueAsync(string assetClass, string symbol, string issuer,
        decimal quantity, string unit, object? payload, CancellationToken ct)
    {
        var cls = Normalise(assetClass);
        if (quantity <= 0) throw new ArgumentException("quantity must be positive");
        await _db.EnsureSchemaAsync("asset_registry", Ddl, ct);
        var id = Guid.NewGuid();
        var payloadJson = JsonSerializer.Serialize(payload ?? new { });
        var quantityText = quantity.ToString("F6", CultureInfo.InvariantCulture);
        var evidence = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes($"{id}|{cls}|{symbol}|{issuer}|{quantityText}|{payloadJson}"))).ToLowerInvariant();
        await _db.ExecuteAsync(
            @"INSERT INTO asset_registry.assets(asset_id,asset_class,symbol,issuer,quantity,unit,payload,evidence_sha256)
              VALUES(@i,@c,@s,@e,@q,@u,@p,@h)",
            ct, ("i", id), ("c", cls), ("s", symbol), ("e", issuer), ("q", quantity),
                ("u", unit), ("p", payloadJson), ("h", evidence));
        return id;
    }

    public async Task<List<Dictionary<string, object?>>> ListAsync(string assetClass, CancellationToken ct)
    {
        var cls = Normalise(assetClass);
        await _db.EnsureSchemaAsync("asset_registry", Ddl, ct);
        return await _db.QueryAsync(
            "SELECT * FROM asset_registry.assets WHERE asset_class=@c ORDER BY issued_utc DESC", ct, ("c", cls));
    }

    public async Task<Dictionary<string, object?>?> VerifyAsync(Guid assetId, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("asset_registry", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"SELECT asset_id,asset_class,symbol,issuer,quantity::text AS quantity_text,payload::text AS payload_text,evidence_sha256
              FROM asset_registry.assets WHERE asset_id=@i",
            ct, ("i", assetId));
        if (rows.Count == 0) return null;
        var r = rows[0];
        var expected = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            $"{r["asset_id"]}|{r["asset_class"]}|{r["symbol"]}|{r["issuer"]}|{r["quantity_text"]}|{r["payload_text"]}"))).ToLowerInvariant();
        return new Dictionary<string, object?>(r)
        {
            ["evidence_valid"] = string.Equals(expected, (string)r["evidence_sha256"]!, StringComparison.Ordinal),
        };
    }
}

/// <summary>
/// Diamond certification — certificate registry with hash-chained
/// verification records (each verification links to the previous anchor).
/// </summary>
public sealed class DiamondCertService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS diamond_cert;
        CREATE TABLE IF NOT EXISTS diamond_cert.certificates(
            cert_id uuid PRIMARY KEY,
            stone_ref text NOT NULL UNIQUE,
            carat numeric(8,3) NOT NULL,
            colour text NOT NULL,
            clarity text NOT NULL,
            cut text NOT NULL,
            origin text NULL,
            cert_sha256 char(64) NOT NULL,
            issued_utc timestamptz NOT NULL DEFAULT now());
        CREATE TABLE IF NOT EXISTS diamond_cert.verifications(
            verification_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            cert_id uuid NOT NULL REFERENCES diamond_cert.certificates(cert_id),
            verifier text NOT NULL,
            result text NOT NULL,
            prev_hash char(64) NULL,
            chain_hash char(64) NOT NULL,
            at_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public DiamondCertService(SovereignDb db) => _db = db;

    public async Task<Guid> IssueAsync(string stoneRef, decimal carat, string colour,
        string clarity, string cut, string? origin, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("diamond_cert", Ddl, ct);
        var id = Guid.NewGuid();
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            $"{id}|{stoneRef}|{carat}|{colour}|{clarity}|{cut}|{origin}"))).ToLowerInvariant();
        await _db.ExecuteAsync(
            @"INSERT INTO diamond_cert.certificates(cert_id,stone_ref,carat,colour,clarity,cut,origin,cert_sha256)
              VALUES(@i,@r,@c,@co,@cl,@cu,@o,@h)",
            ct, ("i", id), ("r", stoneRef), ("c", carat), ("co", colour), ("cl", clarity),
                ("cu", cut), ("o", origin), ("h", hash));
        return id;
    }

    public async Task<long?> VerifyAsync(string stoneRef, string verifier, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("diamond_cert", Ddl, ct);
        var cert = await _db.QueryAsync(
            "SELECT cert_id,cert_sha256 FROM diamond_cert.certificates WHERE stone_ref=@r", ct, ("r", stoneRef));
        if (cert.Count == 0) return null;
        var certId = (Guid)cert[0]["cert_id"]!;
        var certHash = (string)cert[0]["cert_sha256"]!;
        var prev = await _db.QueryAsync(
            "SELECT chain_hash FROM diamond_cert.verifications WHERE cert_id=@c ORDER BY verification_id DESC LIMIT 1",
            ct, ("c", certId));
        var prevHash = prev.Count > 0 ? (string)prev[0]["chain_hash"]! : certHash;
        var chain = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes($"{prevHash}|{verifier}|{DateTimeOffset.UtcNow:O}"))).ToLowerInvariant();
        var rows = await _db.QueryAsync(
            @"INSERT INTO diamond_cert.verifications(cert_id,verifier,result,prev_hash,chain_hash)
              VALUES(@c,@v,'verified',@p,@h) RETURNING verification_id",
            ct, ("c", certId), ("v", verifier), ("p", prevHash), ("h", chain));
        return Convert.ToInt64(rows[0]["verification_id"]);
    }

    public async Task<List<Dictionary<string, object?>>> ListAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("diamond_cert", Ddl, ct);
        return await _db.QueryAsync(
            @"SELECT c.*, (SELECT count(*) FROM diamond_cert.verifications v WHERE v.cert_id=c.cert_id) AS verification_count
              FROM diamond_cert.certificates c ORDER BY issued_utc DESC", ct);
    }
}

/// <summary>
/// Physical storage network — vault/storage node registry with capacity and
/// attestation state tracking.
/// </summary>
public sealed class PhysicalStorageService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS physical_storage;
        CREATE TABLE IF NOT EXISTS physical_storage.nodes(
            node_id uuid PRIMARY KEY,
            site_code text NOT NULL,
            kind text NOT NULL,
            capacity_units numeric(38,6) NOT NULL,
            used_units numeric(38,6) NOT NULL DEFAULT 0,
            attested boolean NOT NULL DEFAULT false,
            registered_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public PhysicalStorageService(SovereignDb db) => _db = db;

    public async Task<Guid> RegisterAsync(string siteCode, string kind, decimal capacityUnits, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("physical_storage", Ddl, ct);
        var id = Guid.NewGuid();
        await _db.ExecuteAsync(
            "INSERT INTO physical_storage.nodes(node_id,site_code,kind,capacity_units) VALUES(@i,@s,@k,@c)",
            ct, ("i", id), ("s", siteCode), ("k", kind), ("c", capacityUnits));
        return id;
    }

    public async Task<bool> AttestAsync(Guid nodeId, decimal usedUnits, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("physical_storage", Ddl, ct);
        return await _db.ExecuteAsync(
            @"UPDATE physical_storage.nodes SET used_units=@u,attested=true
              WHERE node_id=@i AND @u <= capacity_units",
            ct, ("u", usedUnits), ("i", nodeId)) > 0;
    }

    public async Task<object> CapacityAsync(CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("physical_storage", Ddl, ct);
        var rows = await _db.QueryAsync(
            @"SELECT site_code,kind,capacity_units,used_units,attested,
                     CASE WHEN capacity_units>0 THEN ROUND(used_units/capacity_units*100,2) ELSE 0 END AS pct_used
              FROM physical_storage.nodes ORDER BY site_code", ct);
        return new { nodes = rows, generatedUtc = DateTimeOffset.UtcNow };
    }
}

/// <summary>
/// IoT/RFID tracking — tag registration and read-event stream with
/// last-seen resolution.
/// </summary>
public sealed class IotRfidService
{
    private const string Ddl = @"
        CREATE SCHEMA IF NOT EXISTS iot_rfid;
        CREATE TABLE IF NOT EXISTS iot_rfid.tags(
            tag_id text PRIMARY KEY,
            asset_ref text NOT NULL,
            registered_utc timestamptz NOT NULL DEFAULT now());
        CREATE TABLE IF NOT EXISTS iot_rfid.reads(
            read_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            tag_id text NOT NULL REFERENCES iot_rfid.tags(tag_id),
            reader_site text NOT NULL,
            rssi integer NULL,
            at_utc timestamptz NOT NULL DEFAULT now());";

    private readonly SovereignDb _db;
    public IotRfidService(SovereignDb db) => _db = db;

    public async Task RegisterTagAsync(string tagId, string assetRef, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("iot_rfid", Ddl, ct);
        await _db.ExecuteAsync(
            _db.IsSqlServer
                ? @"MERGE iot_rfid.tags WITH (HOLDLOCK) AS T
                    USING (SELECT @t AS tag_id) S ON T.tag_id = S.tag_id
                    WHEN MATCHED THEN UPDATE SET asset_ref = @a
                    WHEN NOT MATCHED THEN INSERT (tag_id, asset_ref) VALUES (@t, @a);"
                : "INSERT INTO iot_rfid.tags(tag_id,asset_ref) VALUES(@t,@a) ON CONFLICT(tag_id) DO UPDATE SET asset_ref=@a",
            ct, ("t", tagId), ("a", assetRef));
    }

    public async Task<long?> ReadAsync(string tagId, string readerSite, int? rssi, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("iot_rfid", Ddl, ct);
        var rows = await _db.QueryAsync(
            "INSERT INTO iot_rfid.reads(tag_id,reader_site,rssi) VALUES(@t,@s,@r) RETURNING read_id",
            ct, ("t", tagId), ("s", readerSite), ("r", rssi));
        return Convert.ToInt64(rows[0]["read_id"]);
    }

    public async Task<Dictionary<string, object?>?> TrackAsync(string tagId, CancellationToken ct)
    {
        await _db.EnsureSchemaAsync("iot_rfid", Ddl, ct);
        var tag = await _db.QueryAsync("SELECT * FROM iot_rfid.tags WHERE tag_id=@t", ct, ("t", tagId));
        if (tag.Count == 0) return null;
        var reads = await _db.QueryAsync(
            "SELECT reader_site,rssi,at_utc FROM iot_rfid.reads WHERE tag_id=@t ORDER BY at_utc DESC LIMIT 50",
            ct, ("t", tagId));
        return new Dictionary<string, object?> { ["tag"] = tag[0], ["reads"] = reads };
    }
}
