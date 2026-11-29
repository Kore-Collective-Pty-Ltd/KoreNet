using KoreNet.Common.Eventing;
using KoreNet.Monetary.V2.Evidence.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;
using System.Numerics;
using System.Text.Json;

namespace KoreNet.Monetary.V2.Evidence.Services;

/// <summary>
/// Read-only live evidence collector for the KoreNet Monetary Layer V2.
/// Reads chain state via JSON-RPC only. Never signs, never submits transactions.
/// Fails closed: unreachable chains report ERROR, never fabricated success.
/// </summary>
public sealed class EvidenceService
{
    private readonly IEventPublisher _publisher;
    private readonly ILogger<EvidenceService> _log;
    private readonly List<ChainConfig> _chains;
    private readonly PolicyBands _policy;
    private readonly int _ttlSeconds;
    private readonly string _topic;
    private readonly string? _ledgerPath;

    private readonly ConcurrentDictionary<string, (ChainEvidence Evidence, DateTimeOffset FetchedAt)> _cache = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _chainLocks = new();
    /// <summary>Incremental eth_getLogs cache: key -> (logs, lastScannedToBlock). Events are immutable; only the tip range is rescanned.</summary>
    private readonly ConcurrentDictionary<string, (List<EvmReader.EthLogEntry> Logs, long ToBlock)> _logScanCache = new();
    private readonly SemaphoreSlim _refreshLock = new(1, 1);
    private DateTimeOffset _lastFullRefresh = DateTimeOffset.MinValue;
    private List<ChainEvidence> _lastSnapshot = [];

    public EvidenceService(IConfiguration cfg, IEventPublisher publisher, ILogger<EvidenceService> log)
    {
        _publisher = publisher;
        _log = log;
        _chains = LoadChains(cfg);
        _policy = cfg.GetSection("MonetaryV2Evidence:Policy:DeviationBands").Get<PolicyBands>() ?? new PolicyBands();
        _ttlSeconds = cfg.GetValue("MonetaryV2Evidence:SnapshotTtlSeconds", 15);
        _topic = cfg.GetValue("MonetaryV2Evidence:Topic", "korenet-monetary-v2-evidence");
        _ledgerPath = cfg["MonetaryV2Evidence:LedgerPath"];
    }

    public IReadOnlyList<ChainConfig> Chains => _chains;
    public PolicyBands Policy => _policy;

    /// <summary>
    /// Append the global supply ledger view to an append-only JSONL ledger.
    /// This is the service's own audit record — not a financial mutation.
    /// </summary>
    private void PersistLedger(IReadOnlyList<ChainEvidence> snapshot)
    {
        if (string.IsNullOrEmpty(_ledgerPath)) return;
        try
        {
            var full = Path.GetFullPath(_ledgerPath);
            var dir = Path.GetDirectoryName(full);
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            var record = new
            {
                ts = DateTimeOffset.UtcNow,
                ledger = BuildSupplyLedger(snapshot),
                reconciliation = BuildReconciliation(snapshot)
            };
            File.AppendAllText(full, JsonSerializer.Serialize(record) + Environment.NewLine);
        }
        catch (Exception ex)
        {
            _log.LogWarning(ex, "supply ledger persist failed (path={Path})", _ledgerPath);
        }
    }

    // ── Config loading ──────────────────────────────────────────────────────

    private static List<ChainConfig> LoadChains(IConfiguration cfg)
    {
        var result = new List<ChainConfig>();
        foreach (var child in cfg.GetSection("Chains").GetChildren())
        {
            var c = new ChainConfig
            {
                Key = child["key"] ?? child.Key,
                Name = child["name"] ?? child.Key,
                ChainId = long.TryParse(child["chainId"], out var id) ? id : 0,
                RpcUrl = ResolveEnv(child["rpcUrl"] ?? string.Empty),
                ClientType = child["clientType"] ?? "evm",
                RestUrl = ResolveEnv(child["restUrl"] ?? string.Empty) is { Length: > 0 } ru ? ru : null,
                NativeDenom = child["nativeDenom"],
                LogScanFromBlock = long.TryParse(child["logScanFromBlock"], out var lsb) ? lsb : null,
                LogRpcUrl = ResolveEnv(child["logRpcUrl"] ?? string.Empty) is { Length: > 0 } lru2 ? lru2 : null,
                Enabled = !bool.TryParse(child["enabled"], out var en) || en,
                Finality = child["finality"] ?? "unknown",
                Role = child["role"] ?? "unknown",
                UnverifiedNote = child["unverifiedNote"]
            };

            foreach (var t in child.GetSection("tokens").GetChildren())
                c.Tokens.Add(new TokenConfig
                {
                    Key = t["key"] ?? "?",
                    Address = t["address"] ?? string.Empty,
                    Symbol = t["symbol"],
                    Decimals = int.TryParse(t["decimals"], out var d) ? d : 18,
                    InScope = !bool.TryParse(t["inScope"], out var ins) || ins,
                    Note = t["note"]
                });

            foreach (var p in child.GetSection("pools").GetChildren())
                c.Pools.Add(new PoolConfig
                {
                    Key = p["key"] ?? "?",
                    Address = p["address"] ?? string.Empty,
                    Dex = p["dex"] ?? "unknown",
                    Kind = p["kind"] ?? "private",
                    InScope = !bool.TryParse(p["inScope"], out var pin) || pin,
                    Note = p["note"],
                    Token0 = p["token0"],
                    Token1 = p["token1"],
                    FeeTier = int.TryParse(p["feeTier"], out var ft) ? ft : null,
                    StateQuery = p["stateQuery"],
                    ReserveMap = p["reserveMap"]
                });

            foreach (var bs in child.GetSection("backingSources").GetChildren())
                c.BackingSources.Add(new BackingSourceConfig
                {
                    Key = bs["key"] ?? "?",
                    Address = bs["address"] ?? string.Empty,
                    QueryJson = bs["queryJson"],
                    Note = bs["note"]
                });

            foreach (var nc in child.GetSection("nonCirculating").GetChildren())
                if (!string.IsNullOrEmpty(nc["address"]))
                    c.NonCirculating.Add(new NonCirculatingConfig
                    {
                        Key = nc["key"] ?? "?",
                        Address = nc["address"]!,
                        Note = nc["note"]
                    });

            c.MonetaryLayer = child["monetaryLayer"];
            c.LockMintBridge = child["lockMintBridge"];

            foreach (var a in child.GetSection("auxContracts").GetChildren())
                if (!string.IsNullOrEmpty(a.Value)) c.AuxContracts[a.Key] = a.Value!;

            foreach (var h in child.GetSection("holders").GetChildren())
                if (!string.IsNullOrEmpty(h.Value)) c.Holders[h.Key] = h.Value!;

            var mw = child.GetSection("masterWallets").GetChildren()
                .Select(m => m.Value).Where(v => !string.IsNullOrEmpty(v)).Cast<string>().ToList();
            c.MasterWallets = mw;

            result.Add(c);
        }
        return result;
    }

    /// <summary>Resolve "${ENV:-default}" and "${ENV}" placeholders used in appsettings.</summary>
    public static string ResolveEnv(string template)
    {
        if (string.IsNullOrEmpty(template) || !template.StartsWith("${")) return template;
        var inner = template[2..].TrimEnd('}');
        string env; string? fallback = null;
        var sep = inner.IndexOf(":-", StringComparison.Ordinal);
        if (sep >= 0) { env = inner[..sep]; fallback = inner[(sep + 2)..]; }
        else env = inner;
        var val = Environment.GetEnvironmentVariable(env);
        if (!string.IsNullOrEmpty(val)) return val;
        return fallback ?? string.Empty;
    }

    // ── Snapshot orchestration ──────────────────────────────────────────────

    public async Task<IReadOnlyList<ChainEvidence>> GetSnapshotAsync(bool force = false, CancellationToken ct = default)
    {
        if (!force && _lastSnapshot.Count > 0 &&
            DateTimeOffset.UtcNow - _lastFullRefresh < TimeSpan.FromSeconds(_ttlSeconds))
            return _lastSnapshot;

        await _refreshLock.WaitAsync(ct);
        try
        {
            if (!force && _lastSnapshot.Count > 0 &&
                DateTimeOffset.UtcNow - _lastFullRefresh < TimeSpan.FromSeconds(_ttlSeconds))
                return _lastSnapshot;

            var tasks = _chains.Where(c => c.Enabled).Select(c => GetChainEvidenceAsync(c, ct));
            var results = await Task.WhenAll(tasks);
            _lastSnapshot = results.ToList();
            _lastFullRefresh = DateTimeOffset.UtcNow;

            PersistLedger(results);

            var env = EventEnvelope.Create("monetary.v2.evidence.snapshot",
                new { chains = results.Select(r => new { r.ChainKey, r.Status, r.BlockNumber, tokens = r.Tokens.Count, pools = r.Pools.Count }) },
                Guid.NewGuid().ToString());
            try { await _publisher.PublishAsync(env, _topic, ct); }
            catch (Exception ex) { _log.LogWarning(ex, "Failed to publish evidence snapshot event"); }

            return _lastSnapshot;
        }
        finally { _refreshLock.Release(); }
    }

    public async Task<ChainEvidence?> GetChainAsync(string chainKey, CancellationToken ct = default)
    {
        var chain = _chains.FirstOrDefault(c =>
            c.Key.Equals(chainKey, StringComparison.OrdinalIgnoreCase) ||
            c.ChainId.ToString() == chainKey);
        if (chain is null) return null;
        if (!chain.Enabled) return DisabledEvidence(chain);

        var cached = _cache.TryGetValue(chain.Key, out var e) &&
                     DateTimeOffset.UtcNow - e.FetchedAt < TimeSpan.FromSeconds(_ttlSeconds)
            ? e.Evidence : null;
        if (cached is not null) return cached;

        var gate = _chainLocks.GetOrAdd(chain.Key, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            if (_cache.TryGetValue(chain.Key, out var e2) &&
                DateTimeOffset.UtcNow - e2.FetchedAt < TimeSpan.FromSeconds(_ttlSeconds))
                return e2.Evidence;
            var ev = await CollectChainAsync(chain, ct);
            _cache[chain.Key] = (ev, DateTimeOffset.UtcNow);
            return ev;
        }
        finally { gate.Release(); }
    }

    private static ChainEvidence DisabledEvidence(ChainConfig c) => new()
    {
        ChainKey = c.Key, ChainName = c.Name, ConfiguredChainId = c.ChainId,
        Status = EvidenceStatus.Error,
        Error = c.UnverifiedNote ?? "chain disabled / unconfigured"
    };

    // ── Per-chain collection ────────────────────────────────────────────────

    private async Task<ChainEvidence> GetChainEvidenceAsync(ChainConfig c, CancellationToken ct)
        => await CollectChainAsync(c, ct);

    private async Task<ChainEvidence> CollectChainAsync(ChainConfig c, CancellationToken ct)
    {
        var ev = new ChainEvidence
        {
            ChainKey = c.Key,
            ChainName = c.Name,
            ConfiguredChainId = c.ChainId
        };

        if (c.ClientType.Equals("cosmos", StringComparison.OrdinalIgnoreCase))
            return await CollectCosmosChainAsync(c, ev, ct);

        if (!c.Enabled || string.IsNullOrEmpty(c.RpcUrl))
        {
            ev.Status = EvidenceStatus.Error;
            ev.Error = c.UnverifiedNote ?? "no RPC endpoint configured";
            return ev;
        }

        EvmReader reader;
        try { reader = new EvmReader(c.RpcUrl); }
        catch (Exception ex)
        {
            ev.Status = EvidenceStatus.Error;
            ev.Error = $"rpc client init failed: {ex.Message}";
            return ev;
        }

        try
        {
            ev.ObservedChainId = await reader.GetChainIdAsync();
            ev.BlockNumber = await reader.GetBlockNumberAsync();
            ev.AsOfTimestamp = ev.BlockNumber is { } bn
                ? await SafeTimestamp(reader, bn)
                : DateTimeOffset.UtcNow;

            if (c.ChainId != 0 && ev.ObservedChainId != c.ChainId)
            {
                ev.Status = EvidenceStatus.Error;
                ev.Error = $"chainId mismatch: configured {c.ChainId}, observed {ev.ObservedChainId}";
                await PublishChainError(c, ev.Error);
                return ev;
            }
        }
        catch (Exception ex)
        {
            ev.Status = EvidenceStatus.Error;
            ev.Error = $"rpc unreachable: {ex.Message}";
            await PublishChainError(c, ev.Error);
            return ev;
        }

        // Contract code existence
        var contractAddrs = new Dictionary<string, string>();
        foreach (var t in c.Tokens) contractAddrs[$"token:{t.Key}"] = t.Address;
        foreach (var p in c.Pools) contractAddrs[$"pool:{p.Key}"] = p.Address;
        if (c.MonetaryLayer is not null) contractAddrs["monetaryLayer"] = c.MonetaryLayer;
        if (c.LockMintBridge is not null) contractAddrs["lockMintBridge"] = c.LockMintBridge;
        foreach (var (ak, aa) in c.AuxContracts) contractAddrs[$"aux:{ak}"] = aa;
        foreach (var (hk, ha) in c.Holders) contractAddrs[$"holder:{hk}"] = ha;

        foreach (var (k, a) in contractAddrs)
        {
            try { ev.ContractCode[k] = await reader.HasCodeAsync(a) ? "DEPLOYED" : "NO_CODE"; }
            catch { ev.ContractCode[k] = "READ_ERROR"; }
        }

        // Tokens
        foreach (var t in c.Tokens)
        {
            var te = new TokenEvidence
            {
                Key = t.Key, Address = t.Address, Symbol = t.Symbol,
                Decimals = t.Decimals, InScope = t.InScope,
                Deployed = ev.ContractCode.GetValueOrDefault($"token:{t.Key}") == "DEPLOYED"
            };
            if (te.Deployed)
            {
                try
                {
                    var supply = await reader.CallUintAsync(t.Address, "totalSupply()");
                    te.TotalSupply = supply.ToString();
                    te.TotalSupplyFormatted = EvmReader.FormatUnits(supply, t.Decimals);
                    var sym = await reader.CallStringAsync(t.Address, "symbol()");
                    if (!string.IsNullOrEmpty(sym)) te.Symbol = sym;
                }
                catch (Exception ex) { te.TotalSupply = $"READ_ERROR:{ex.Message}"; }

                var holdersAndWallets = c.Holders
                    .Concat(c.MasterWallets.Select(m =>
                        new KeyValuePair<string, string>("masterWallet:" + m[..8], m)));
                foreach (var (hk, ha) in holdersAndWallets)
                {
                    try
                    {
                        var b = await reader.CallUintWithAddressArgAsync(t.Address, "balanceOf(address)", ha);
                        te.Balances[hk] = b.ToString();
                    }
                    catch { te.Balances[hk] = "READ_ERROR"; }
                }

                if (c.NonCirculating.Count > 0 && BigInteger.TryParse(te.TotalSupply, out var ts))
                {
                    BigInteger excluded = BigInteger.Zero;
                    var anyRead = false;
                    foreach (var nc in c.NonCirculating)
                    {
                        string bal;
                        try
                        {
                            bal = (await reader.CallUintWithAddressArgAsync(t.Address, "balanceOf(address)", nc.Address)).ToString();
                        }
                        catch { bal = "READ_ERROR"; }
                        te.NonCirculating[nc.Key] = bal;
                        if (BigInteger.TryParse(bal, out var bu)) { excluded += bu; anyRead = true; }
                    }
                    if (anyRead)
                    {
                        var circ = ts - excluded;
                        if (circ < BigInteger.Zero) circ = BigInteger.Zero;
                        te.CirculatingSupply = circ.ToString();
                        te.CirculatingSupplyFormatted = EvmReader.FormatUnits(circ, t.Decimals);
                    }
                }
            }
            ev.Tokens.Add(te);
        }

        // Pools
        var blockTs = ev.AsOfTimestamp;
        var staleAfter = c.Key.Equals("ethereum", StringComparison.OrdinalIgnoreCase)
            ? TimeSpan.FromMinutes(10) : TimeSpan.FromMinutes(5);
        var isStale = DateTimeOffset.UtcNow - blockTs > staleAfter;

        foreach (var p in c.Pools.Where(p => p.InScope))
        {
            var pe = new PoolEvidence
            {
                Key = p.Key, Address = p.Address, Dex = p.Dex, Kind = p.Kind,
                InScope = p.InScope, Note = p.Note,
                Deployed = ev.ContractCode.GetValueOrDefault($"pool:{p.Key}") == "DEPLOYED",
                BlockNumber = ev.BlockNumber?.ToString()
            };
            if (!pe.Deployed)
            {
                pe.Status = EvidenceStatus.Error;
                pe.Error = "pool contract has no code at configured address";
                ev.Pools.Add(pe);
                continue;
            }

            try
            {
                if (p.Kind == "uniswap-v3")
                    await FillUniV3Pool(reader, c, p, pe, isStale);
                else
                    await FillPrivatePool(reader, c, p, pe, isStale);
            }
            catch (Exception ex)
            {
                pe.Status = EvidenceStatus.Error;
                pe.Error = ex.Message;
            }
            ev.Pools.Add(pe);
        }

        // MonetaryLayerV2
        if (c.MonetaryLayer is not null)
        {
            var me = new MonetaryEvidence { Address = c.MonetaryLayer, Deployed = ev.ContractCode.GetValueOrDefault("monetaryLayer") == "DEPLOYED" };
            if (me.Deployed)
            {
                try
                {
                    me.Paused = await reader.CallBoolAsync(c.MonetaryLayer, "paused()");

                    // Probe ABI variant: v2 policyState() tuple, then legacy USD6 getters,
                    // then v2 individual getters. Reverted/empty calls return null.
                    var ps = await reader.TryCallAsync(c.MonetaryLayer, "policyState()");
                    if (ps is { Length: >= 384 })
                    {
                        me.AbiVariant = "v2-policyState";
                        me.GenesisSeedComplete = EvmReader.WordBool(ps, 0) ? "true" : "false";
                        // policyState(): genesisSeedComplete, genesisM0Amount, genesisTimestamp,
                        // m0SovereignReserves, m1Circulating, m1TotalMinted, m1TotalBurned,
                        // reserveRatioBps, m1MintableHeadroom, reserveCoverage, totalBurnCycles, totalMintOperations
                        me.M0SovereignReserves = EvmReader.WordUint(ps, 3).ToString();
                        me.M1Circulating = EvmReader.WordUint(ps, 4).ToString();
                        me.M1TotalMinted = EvmReader.WordUint(ps, 5).ToString();
                        me.M1TotalBurned = EvmReader.WordUint(ps, 6).ToString();
                        me.ReserveRatioBps = EvmReader.WordUint(ps, 7).ToString();
                        me.MintableHeadroom = EvmReader.WordUint(ps, 8).ToString();
                        me.ReserveCoverageBps = EvmReader.WordUint(ps, 9).ToString();
                    }
                    else
                    {
                        var legacyReserve = await reader.TryCallAsync(c.MonetaryLayer, "totalReserveUsd6()");
                        if (legacyReserve is { Length: >= 32 })
                        {
                            me.AbiVariant = "legacy-usd6";
                            me.TotalReserveUsd6 = EvmReader.WordUint(legacyReserve, 0).ToString();
                            me.FreeReserveUsd6 = await UintOrNull(reader, c.MonetaryLayer, "freeReserveUsd6()");
                            me.OutstandingM1Usd6 = await UintOrNull(reader, c.MonetaryLayer, "outstandingM1Usd6()");
                            me.OutstandingM2Usd6 = await UintOrNull(reader, c.MonetaryLayer, "outstandingM2Usd6()");
                            me.CollateralizationBps = await UintOrNull(reader, c.MonetaryLayer, "collateralizationBps()");
                            // Map legacy surface onto canonical fields for downstream consumers.
                            me.M0SovereignReserves = me.TotalReserveUsd6;
                            me.M1Circulating = me.OutstandingM1Usd6;
                            me.ReserveCoverageBps = me.CollateralizationBps;
                        }
                        else
                        {
                            var m0 = await reader.TryCallAsync(c.MonetaryLayer, "m0SovereignReserves()");
                            if (m0 is { Length: >= 32 })
                            {
                                me.AbiVariant = "v2-getters";
                                me.M0SovereignReserves = EvmReader.WordUint(m0, 0).ToString();
                                me.M1Circulating = await UintOrNull(reader, c.MonetaryLayer, "m1Circulating()");
                                me.M1TotalMinted = await UintOrNull(reader, c.MonetaryLayer, "m1TotalMinted()");
                                me.M1TotalBurned = await UintOrNull(reader, c.MonetaryLayer, "m1TotalBurned()");
                                me.ReserveRatioBps = await UintOrNull(reader, c.MonetaryLayer, "reserveRatioBps()");
                                me.MintableHeadroom = await UintOrNull(reader, c.MonetaryLayer, "m1MintableHeadroom()");
                                me.ReserveCoverageBps = await UintOrNull(reader, c.MonetaryLayer, "reserveCoverage()");
                                me.GenesisSeedComplete = await BoolOrNull(reader, c.MonetaryLayer, "genesisSeedComplete");
                            }
                            else
                            {
                                me.Error = "no readable monetary policy interface (policyState/legacy/v2-getters all reverted)";
                            }
                        }
                    }
                }
                catch (Exception ex) { me.Error = ex.Message; }
            }
            else me.Error = "no code at configured address";
            ev.Monetary = me;
        }

        // Bridge locked balances + event correlation
        if (c.LockMintBridge is not null &&
            ev.ContractCode.GetValueOrDefault("lockMintBridge") == "DEPLOYED")
        {
            var be = new BridgeEvidence { ChainKey = c.Key, BridgeAddress = c.LockMintBridge, Deployed = true };
            foreach (var t in c.Tokens.Where(t => t.InScope))
            {
                try
                {
                    var b = await reader.CallUintWithAddressArgAsync(t.Address, "balanceOf(address)", c.LockMintBridge);
                    be.LockedBalances[t.Key] = b.ToString();
                }
                catch { be.LockedBalances[t.Key] = "READ_ERROR"; }
            }
            ev.Bridges.Add(be);
        }

        // Ownership / proxy / role probes on in-scope contracts
        foreach (var (pk, pa) in contractAddrs.Where(kv =>
                     kv.Key.StartsWith("token:", StringComparison.Ordinal) ||
                     kv.Key is "monetaryLayer" or "lockMintBridge"))
        {
            ev.Probes.Add(await ProbeContractAsync(reader, pk, pa, ct));
        }

        // Bridge event scan + token mint/burn transfer reconstruction.
        // Logs are immutable: an incremental cache rescans only (lastToBlock+1 .. tip).
        var scanFrom = c.LogScanFromBlock ?? 0;
        var scanTo = ev.BlockNumber ?? 0;
        if (scanTo > scanFrom && ev.Bridges.Count > 0)
        {
            EvmReader? logReader = null;
            if (!string.IsNullOrEmpty(c.LogRpcUrl) && c.LogRpcUrl != c.RpcUrl)
                logReader = new EvmReader(c.LogRpcUrl);
            var lr = logReader ?? reader;
            try
            {
                foreach (var be in ev.Bridges.Where(b => b.Deployed))
                {
                    try
                    {
                        var logs = await ScanLogsIncrementalAsync(lr, $"bridge:{c.Key}:{be.BridgeAddress}",
                            be.BridgeAddress, scanFrom, scanTo, null);
                        be.Events = logs.Select(DecodeBridgeLog).Where(e => e is not null).Cast<BridgeEventEvidence>().ToList();
                        be.ScanNote = $"incremental log scan through block {scanTo}: {logs.Count} raw logs, {be.Events.Count} decoded";
                    }
                    catch (Exception ex) { be.ScanNote = $"log scan failed: {ex.Message}"; }
                }
                foreach (var te in ev.Tokens.Where(t => t.InScope && t.Deployed && t.TotalSupply is not null))
                {
                    try { await AggregateTokenTransfersAsync(lr, c.Key, te, scanFrom, scanTo); }
                    catch (Exception ex) { te.ScanError = $"transferScanError:{ex.Message}"; }
                }
            }
            finally { logReader?.Dispose(); }
        }

        // Roll up chain status
        var anyError = ev.Tokens.Any(t => t.TotalSupply?.StartsWith("READ_ERROR") == true) ||
                       ev.Pools.Any(p => p.Status == EvidenceStatus.Error) ||
                       ev.Monetary?.Error is not null;
        ev.Status = anyError ? EvidenceStatus.Error :
                    isStale ? EvidenceStatus.Stale : EvidenceStatus.Reconciled;
        if (ev.Monetary?.Paused == true) ev.Status = EvidenceStatus.Frozen;

        return ev;
    }

    // ── Cosmos SDK / CosmWasm collection (non-EVM chains) ───────────────────

    private async Task<ChainEvidence> CollectCosmosChainAsync(ChainConfig c, ChainEvidence ev, CancellationToken ct)
    {
        if (!c.Enabled || string.IsNullOrEmpty(c.RestUrl))
        {
            ev.Status = EvidenceStatus.Error;
            ev.Error = c.UnverifiedNote ?? "no LCD REST endpoint configured";
            return ev;
        }

        using var reader = new CosmosReader(c.RestUrl);

        CosmosReader.LatestBlock latest;
        try { latest = await reader.GetLatestBlockAsync(); }
        catch (Exception ex)
        {
            ev.Status = EvidenceStatus.Error;
            ev.Error = $"lcd unreachable: {ex.Message}";
            await PublishChainError(c, ev.Error);
            return ev;
        }

        ev.ChainIdText = latest.ChainId;
        ev.BlockNumber = latest.Height;
        ev.AsOfTimestamp = latest.Time;
        // Cosmos chains have no numeric EVM chainId; ConfiguredChainId stays 0
        // and the real chain identifier is carried in ChainIdText.

        // Native bank supplies
        try { ev.NativeDenoms = await reader.GetSupplyAsync(); }
        catch (Exception ex) { ev.Error = $"bank supply read failed: {ex.Message}"; }

        var contractAddrs = new Dictionary<string, string>();
        foreach (var t in c.Tokens) contractAddrs[$"token:{t.Key}"] = t.Address;
        foreach (var p in c.Pools) contractAddrs[$"pool:{p.Key}"] = p.Address;
        foreach (var bs in c.BackingSources) contractAddrs[$"backing:{bs.Key}"] = bs.Address;
        foreach (var (ak, aa) in c.AuxContracts)
            if (aa.StartsWith("amitis", StringComparison.Ordinal) || aa.StartsWith("cosmos", StringComparison.Ordinal))
                contractAddrs[$"aux:{ak}"] = aa;

        foreach (var (k, a) in contractAddrs)
        {
            var info = await reader.GetContractInfoAsync(a);
            ev.ContractCode[k] = info is null ? "NO_CODE" : "DEPLOYED";
            if (info is not null)
                ev.ContractCode[$"{k}:label"] = info.Label ?? "";
        }

        // CW20 tokens
        foreach (var t in c.Tokens)
        {
            var te = new TokenEvidence
            {
                Key = t.Key, Address = t.Address, Symbol = t.Symbol,
                Decimals = t.Decimals, InScope = t.InScope,
                Deployed = ev.ContractCode.GetValueOrDefault($"token:{t.Key}") == "DEPLOYED"
            };
            if (te.Deployed)
            {
                var info = await reader.GetCw20TokenInfoAsync(t.Address);
                if (info is not null)
                {
                    te.Symbol = string.IsNullOrEmpty(info.Symbol) ? te.Symbol : info.Symbol;
                    if (info.Decimals > 0) te.Decimals = info.Decimals;
                    te.TotalSupply = info.TotalSupply;
                    te.TotalSupplyFormatted = EvmReader.FormatUnits(BigInteger.Parse(info.TotalSupply), te.Decimals);
                }
                else te.TotalSupply = "READ_ERROR:not a cw20 token or query failed";

                var holdersAndWallets = c.Holders
                    .Concat(c.MasterWallets.Select(m => new KeyValuePair<string, string>("masterWallet:" + m[..Math.Min(8, m.Length)], m)));
                foreach (var (hk, ha) in holdersAndWallets)
                {
                    try { te.Balances[hk] = await reader.GetCw20BalanceAsync(t.Address, ha); }
                    catch { te.Balances[hk] = "READ_ERROR"; }
                }

                if (c.NonCirculating.Count > 0 && BigInteger.TryParse(te.TotalSupply, out var ts))
                {
                    BigInteger excluded = BigInteger.Zero;
                    var anyRead = false;
                    foreach (var nc in c.NonCirculating)
                    {
                        string bal;
                        try { bal = await reader.GetCw20BalanceAsync(t.Address, nc.Address); }
                        catch { bal = "READ_ERROR"; }
                        te.NonCirculating[nc.Key] = bal;
                        if (BigInteger.TryParse(bal, out var bu)) { excluded += bu; anyRead = true; }
                    }
                    if (anyRead)
                    {
                        var circ = ts - excluded;
                        if (circ < BigInteger.Zero) circ = BigInteger.Zero;
                        te.CirculatingSupply = circ.ToString();
                        te.CirculatingSupplyFormatted = EvmReader.FormatUnits(circ, t.Decimals);
                    }
                }
            }
            ev.Tokens.Add(te);
        }

        // Pools (wasm state queries)
        var blockTs = ev.AsOfTimestamp;
        var isStale = DateTimeOffset.UtcNow - blockTs > TimeSpan.FromMinutes(10);
        foreach (var p in c.Pools.Where(p => p.InScope))
        {
            var pe = new PoolEvidence
            {
                Key = p.Key, Address = p.Address, Dex = p.Dex, Kind = p.Kind,
                InScope = p.InScope, Note = p.Note,
                Deployed = ev.ContractCode.GetValueOrDefault($"pool:{p.Key}") == "DEPLOYED",
                BlockNumber = ev.BlockNumber?.ToString()
            };
            if (!pe.Deployed)
            {
                pe.Status = EvidenceStatus.Error;
                pe.Error = "contract has no code at configured address";
                ev.Pools.Add(pe);
                continue;
            }
            try { await FillCosmosPool(reader, c, p, pe, isStale); }
            catch (Exception ex) { pe.Status = EvidenceStatus.Error; pe.Error = ex.Message; }
            ev.Pools.Add(pe);
        }

        // Backing sources (e.g. PoR aggregators)
        foreach (var bs in c.BackingSources)
        {
            var be = new BackingEvidence
            {
                Key = bs.Key, Address = bs.Address,
                Deployed = ev.ContractCode.GetValueOrDefault($"backing:{bs.Key}") == "DEPLOYED"
            };
            if (be.Deployed)
            {
                var info = await reader.GetContractInfoAsync(bs.Address);
                be.Label = info?.Label;
                be.CodeId = info?.CodeId;
                var query = ParseQuery(bs.QueryJson) ?? new Dictionary<string, object> { ["latest_round"] = new { } };
                var data = await reader.TrySmartQueryAsync(bs.Address, query);
                if (data is { } d)
                {
                    be.QueryKind = bs.QueryJson is null ? "latest_round" : "custom";
                    if (d.ValueKind == JsonValueKind.Object)
                    {
                        be.LatestRoundId = GetJsonString(d, "round_id");
                        be.ReserveAmount = GetJsonString(d, "reserve_amount");
                        be.RoundStatus = GetJsonString(d, "status");
                        be.RoundBlockHeight = GetJsonLong(d, "block_height");
                        be.RoundUpdatedAt = GetJsonTime(d, "updated_at");
                    }
                    else if (d.ValueKind == JsonValueKind.Null)
                    {
                        be.RoundStatus = "NO_ROUNDS"; // contract responded; aggregator has no rounds yet
                    }
                    else be.Error = "unexpected smart-query response shape";
                }
                else be.Error = "smart query failed or unsupported";
            }
            else be.Error = "no contract at configured address";
            ev.Backings.Add(be);
        }

        var anyError = ev.Tokens.Any(t => t.TotalSupply?.StartsWith("READ_ERROR") == true) ||
                       ev.Pools.Any(p => p.Status == EvidenceStatus.Error) ||
                       ev.Backings.Any(b => b.Error is not null);
        ev.Status = anyError ? EvidenceStatus.Error :
                    isStale ? EvidenceStatus.Stale : EvidenceStatus.Reconciled;
        return ev;
    }

    private async Task FillCosmosPool(CosmosReader reader, ChainConfig c, PoolConfig p, PoolEvidence pe, bool isStale)
    {
        if (string.IsNullOrEmpty(p.StateQuery))
            throw new InvalidOperationException("cosmos pool requires stateQuery");
        var query = ParseQuery(p.StateQuery)
            ?? throw new InvalidOperationException($"invalid stateQuery JSON: {p.StateQuery}");
        var data = await reader.SmartQueryAsync(p.Address, query);

        var reserveMap = ParseReserveMap(p.ReserveMap);
        var reserves = new List<(string TokenKey, string Field, BigInteger Amount)>();
        foreach (var (tokenKey, field) in reserveMap)
        {
            var raw = GetJsonString(data, field);
            if (raw is null) continue;
            if (!BigInteger.TryParse(raw, out var amt)) continue;
            reserves.Add((tokenKey, field, amt));
        }
        if (reserves.Count == 0)
            throw new InvalidOperationException($"stateQuery returned no mapped reserve fields (map: {p.ReserveMap})");

        // Token addresses/decimals: resolve tokenKey -> TokenConfig
        var cfgTokens = c.Tokens.Where(t => reserveMap.Any(r => r.TokenKey == t.Key)).ToList();
        var primary = reserves[0];
        pe.Token0 = cfgTokens.FirstOrDefault(t => t.Key == primary.TokenKey)?.Address;
        pe.Token1 = reserves.Count > 1 ? cfgTokens.FirstOrDefault(t => t.Key == reserves[1].TokenKey)?.Address : c.NativeDenom;
        pe.Reserve0 = primary.Amount.ToString();
        pe.Reserve0Formatted = EvmReader.FormatUnits(primary.Amount,
            cfgTokens.FirstOrDefault(t => t.Key == primary.TokenKey)?.Decimals ?? 6);
        if (reserves.Count > 1)
        {
            var second = reserves[1];
            var d1 = second.TokenKey == "AMTS" || second.TokenKey == "NATIVE"
                ? 6 // uamts is 6dp on amitis-network
                : cfgTokens.FirstOrDefault(t => t.Key == second.TokenKey)?.Decimals ?? 6;
            pe.Reserve1 = second.Amount.ToString();
            pe.Reserve1Formatted = EvmReader.FormatUnits(second.Amount, d1);
            pe.PoolPrice = EvmReader.ComputePrice(primary.Amount,
                cfgTokens.FirstOrDefault(t => t.Key == primary.TokenKey)?.Decimals ?? 6,
                second.Amount, d1);
        }
        pe.ReferencePrice = ReferenceFor(c, p, pe.Token0, pe.Token1);
        pe.DeviationBps = EvmReader.DeviationBps(pe.PoolPrice, pe.ReferencePrice);
        pe.LpOwnership = "cosmwasm contract custody — LP shares held by contract state, see pool_state.total_shares where exposed";

        var total = reserves.Aggregate(BigInteger.Zero, (acc, r) => acc + r.Amount);
        var fundedCount = reserves.Count(r => r.Amount > 0);
        pe.Status = total.IsZero ? EvidenceStatus.Unfunded
                  : fundedCount < reserves.Count ? EvidenceStatus.Funded
                  : isStale ? EvidenceStatus.Stale
                  : EvidenceStatus.Trading;
        if (reserves.Count == 1) pe.Status = total.IsZero ? EvidenceStatus.Unfunded : EvidenceStatus.Funded;
    }

    /// <summary>Parse a reserve map string "KEY=jsonField,KEY2=jsonField2" (dots allowed for nesting).</summary>
    public static List<(string TokenKey, string Field)> ParseReserveMap(string? map)
    {
        var result = new List<(string, string)>();
        if (string.IsNullOrWhiteSpace(map)) return result;
        foreach (var pair in map.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            var idx = pair.IndexOf('=');
            if (idx <= 0 || idx == pair.Length - 1) continue;
            result.Add((pair[..idx].Trim(), pair[(idx + 1)..].Trim()));
        }
        return result;
    }

    /// <summary>Parse a JSON smart-query string into an anonymous-friendly dictionary structure.</summary>
    public static Dictionary<string, object>? ParseQuery(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try
        {
            using var doc = JsonDocument.Parse(json);
            return ToDict(doc.RootElement);
        }
        catch { return null; }
    }

    private static Dictionary<string, object> ToDict(JsonElement el)
    {
        var d = new Dictionary<string, object>();
        foreach (var p in el.EnumerateObject())
            d[p.Name] = p.Value.ValueKind == JsonValueKind.Object ? ToDict(p.Value)
                     : p.Value.ValueKind == JsonValueKind.Array ? p.Value.EnumerateArray().Select(e => e.ToString()).ToList()
                     : p.Value.ToString();
        return d;
    }

    /// <summary>Read a possibly dot-nested string field from a JSON element.</summary>
    public static string? GetJsonString(JsonElement el, string path)
    {
        var cur = el;
        foreach (var seg in path.Split('.'))
        {
            if (cur.ValueKind != JsonValueKind.Object || !cur.TryGetProperty(seg, out cur)) return null;
        }
        return cur.ValueKind == JsonValueKind.String ? cur.GetString()
             : cur.ValueKind is JsonValueKind.Number or JsonValueKind.True or JsonValueKind.False ? cur.GetRawText()
             : null;
    }

    public static long? GetJsonLong(JsonElement el, string path)
        => long.TryParse(GetJsonString(el, path), out var v) ? v : null;

    public static DateTimeOffset? GetJsonTime(JsonElement el, string path)
    {
        var s = GetJsonString(el, path);
        if (s is null) return null;
        if (long.TryParse(s, out var epoch)) return DateTimeOffset.FromUnixTimeSeconds(epoch);
        return DateTimeOffset.TryParse(s, out var t) ? t : null;
    }

    private static async Task<string?> UintOrNull(EvmReader reader, string address, string signature)
        => await reader.TryCallAsync(address, signature) is { Length: >= 32 } d
            ? EvmReader.WordUint(d, 0).ToString() : null;

    private static async Task<string?> BoolOrNull(EvmReader reader, string address, string signature)
        => await reader.TryCallAsync(address, signature) is { Length: >= 32 } d
            ? (EvmReader.WordBool(d, 0) ? "true" : "false") : null;

    private async Task<DateTimeOffset> SafeTimestamp(EvmReader reader, long block)
    {
        try { return await reader.GetBlockTimestampAsync(block); }
        catch { return DateTimeOffset.UtcNow; }
    }

    private async Task FillPrivatePool(EvmReader reader, ChainConfig c, PoolConfig p, PoolEvidence pe, bool isStale)
    {
        var r0 = await reader.CallUintAsync(p.Address, "reserve0()");
        var r1 = await reader.CallUintAsync(p.Address, "reserve1()");
        pe.Token0 = await reader.CallAddressAsync(p.Address, "token0()");
        pe.Token1 = await reader.CallAddressAsync(p.Address, "token1()");

        var d0 = await ResolveDecimalsAsync(reader, c, pe.Token0);
        var d1 = await ResolveDecimalsAsync(reader, c, pe.Token1);
        pe.Reserve0 = r0.ToString();
        pe.Reserve1 = r1.ToString();
        pe.Reserve0Formatted = EvmReader.FormatUnits(r0, d0);
        pe.Reserve1Formatted = EvmReader.FormatUnits(r1, d1);
        pe.PoolPrice = EvmReader.ComputePrice(r0, d0, r1, d1);
        pe.ReferencePrice = ReferenceFor(c, p, pe.Token0, pe.Token1);
        pe.DeviationBps = EvmReader.DeviationBps(pe.PoolPrice, pe.ReferencePrice);
        pe.LpOwnership = "LP ownership not exposed by pair ABI; track via factory/LP totalSupply off-band";

        pe.Status = (r0.IsZero && r1.IsZero) ? EvidenceStatus.Unfunded
                  : (r0.IsZero || r1.IsZero) ? EvidenceStatus.Funded
                  : isStale ? EvidenceStatus.Stale
                  : EvidenceStatus.Trading;
    }

    private async Task FillUniV3Pool(EvmReader reader, ChainConfig c, PoolConfig p, PoolEvidence pe, bool isStale)
    {
        // slot0() returns a tuple; liquidity() returns uint128; token balances give effective depth.
        _ = await reader.CallTupleAsync(p.Address, "slot0()", 7); // verify readability; tick detail not surfaced in V1 evidence
        var liq = await reader.CallUintAsync(p.Address, "liquidity()");
        var t0 = p.Token0 ?? await reader.CallAddressAsync(p.Address, "token0()");
        var t1 = p.Token1 ?? await reader.CallAddressAsync(p.Address, "token1()");
        pe.Token0 = t0; pe.Token1 = t1;

        BigInteger bal0 = BigInteger.Zero, bal1 = BigInteger.Zero;
        if (!string.IsNullOrEmpty(t0)) bal0 = await reader.CallUintWithAddressArgAsync(t0, "balanceOf(address)", p.Address);
        if (!string.IsNullOrEmpty(t1)) bal1 = await reader.CallUintWithAddressArgAsync(t1, "balanceOf(address)", p.Address);

        var d0 = await ResolveDecimalsAsync(reader, c, t0);
        var d1 = await ResolveDecimalsAsync(reader, c, t1);
        pe.Reserve0 = bal0.ToString();
        pe.Reserve1 = bal1.ToString();
        pe.Reserve0Formatted = EvmReader.FormatUnits(bal0, d0);
        pe.Reserve1Formatted = EvmReader.FormatUnits(bal1, d1);
        pe.PoolPrice = EvmReader.ComputePrice(bal0, d0, bal1, d1);
        pe.ReferencePrice = ReferenceFor(c, p, t0, t1);
        pe.DeviationBps = EvmReader.DeviationBps(pe.PoolPrice, pe.ReferencePrice);
        pe.LpOwnership = $"activeLiquidity={liq}; UniV3 positions are NFTs (see position manager)";

        // Effective in-range liquidity may be zero even when balances exist (one-sided offer above spot).
        var bothFunded = !bal0.IsZero && !bal1.IsZero;
        var inRange = liq > 0;
        pe.Status = (!bothFunded && bal0.IsZero && bal1.IsZero) ? EvidenceStatus.Unfunded
                  : (!bothFunded) ? EvidenceStatus.Funded
                  : (!inRange) ? EvidenceStatus.Funded   // standing offer, no active liquidity
                  : isStale ? EvidenceStatus.Stale
                  : EvidenceStatus.Trading;
    }

    /// <summary>Resolve token decimals: on-chain decimals() first, then estate config, then 18.</summary>
    private static async Task<int> ResolveDecimalsAsync(EvmReader reader, ChainConfig c, string? tokenAddress)
    {
        if (!string.IsNullOrEmpty(tokenAddress))
        {
            try
            {
                var d = await reader.CallUintAsync(tokenAddress, "decimals()");
                if (d > 0 && d <= 36) return (int)d;
            }
            catch { }
            var cfg = c.Tokens.FirstOrDefault(x =>
                x.Address.Equals(tokenAddress, StringComparison.OrdinalIgnoreCase));
            if (cfg is not null) return cfg.Decimals;
        }
        return 18;
    }

    /// <summary>
    /// Reference price policy — deliberately conservative:
    ///  - Only a pair of the SAME token contract has a canonical 1:1 reference.
    ///  - KUSDv2/DC is an accounting relationship (1 KUSDv2 = 1 DC), not a market;
    ///    no pool is seeded against "DC" as a second asset.
    ///  - KSOVv2 reference valuation must come from approved oracle/governance —
    ///    this service returns null rather than fabricating a price.
    /// </summary>
    private static string? ReferenceFor(ChainConfig c, PoolConfig p, string? token0, string? token1)
    {
        if (string.IsNullOrEmpty(token0) || string.IsNullOrEmpty(token1)) return null;
        if (token0.Equals(token1, StringComparison.OrdinalIgnoreCase)) return "1";
        return null;
    }

    // ── Contract probes (owner / proxy / roles) ─────────────────────────────

    private const string Eip1967ImplSlot = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc";
    private const string Eip1967AdminSlot = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103";
    private const string Eip1967BeaconSlot = "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50";

    private static readonly (string Name, string RoleId)[] ProbeRoles =
    [
        ("DEFAULT_ADMIN_ROLE", new string('0', 64)),
        ("PAUSER_ROLE", EvmReader.Bytes32Hex("PAUSER_ROLE")),
        ("MINTER_ROLE", EvmReader.Bytes32Hex("MINTER_ROLE")),
        ("BURNER_ROLE", EvmReader.Bytes32Hex("BURNER_ROLE")),
        ("SIGNER_ROLE", EvmReader.Bytes32Hex("SIGNER_ROLE")),
        ("RELAYER_ROLE", EvmReader.Bytes32Hex("RELAYER_ROLE")),
    ];

    private static async Task<ContractProbe> ProbeContractAsync(EvmReader reader, string key, string address, CancellationToken ct)
    {
        var probe = new ContractProbe { Key = key, Address = address };
        probe.Owner = await reader.TryCallAddressAsync(address, "owner()");
        probe.Paused = await reader.TryCallAsync(address, "paused()") is { Length: >= 32 } d
            ? (EvmReader.WordBool(d, 0) ? "true" : "false") : null;

        foreach (var (slotName, slot) in new[]
        {
            ("Eip1967Implementation", Eip1967ImplSlot),
            ("Eip1967Admin", Eip1967AdminSlot),
            ("Eip1967Beacon", Eip1967BeaconSlot),
        })
        {
            try
            {
                var raw = await reader.GetStorageAtAsync(address, slot);
                if (raw is { Length: >= 66 } && raw != "0x" + new string('0', 64))
                {
                    var addr = "0x" + raw[^40..].ToLowerInvariant();
                    switch (slotName)
                    {
                        case "Eip1967Implementation": probe.Eip1967Implementation = addr; break;
                        case "Eip1967Admin": probe.Eip1967Admin = addr; break;
                        case "Eip1967Beacon": probe.Eip1967Beacon = addr; break;
                    }
                }
            }
            catch { /* slot read unsupported */ }
        }

        foreach (var (roleName, roleId) in ProbeRoles)
        {
            ct.ThrowIfCancellationRequested();
            try
            {
                var count = await reader.CallUintWithBytes32ArgAsync(address, "getRoleMemberCount(bytes32)", roleId);
                if (count > 0)
                {
                    probe.RoleMemberCounts[roleName] = count.ToString();
                    var members = new List<string>();
                    var limit = count > 10 ? 10 : (int)count;
                    for (var i = 0; i < limit; i++)
                    {
                        var member = await reader.TryCallAddressWithArgsAsync(address, "getRoleMember(bytes32,uint256)", roleId, i.ToString("x").PadLeft(64, '0'));
                        if (member is not null) members.Add(member);
                    }
                    if (members.Count > 0) probe.RoleMembers[roleName] = members;
                }
            }
            catch { /* contract has no AccessControl surface */ }
        }
        return probe;
    }

    // ── Bridge event decoding ───────────────────────────────────────────────

    private static readonly string T_MintedFromLock = EvmReader.Topic("MintedFromLock(bytes32,uint256,uint256,address,address,uint256)");
    private static readonly string T_BurnForUnlock = EvmReader.Topic("BurnForUnlock(uint256,address,address,uint256,uint256,bytes32)");
    private static readonly string T_AssetRegistered = EvmReader.Topic("AssetRegistered(bytes32,address,uint256,address)");
    private static readonly string T_AssetEnabled = EvmReader.Topic("AssetEnabled(bytes32,bool)");
    private static readonly string T_FedThreshold = EvmReader.Topic("FederationThresholdSet(uint256,uint256)");
    private static readonly string T_SignerAdded = EvmReader.Topic("SignerAdded(address)");
    private static readonly string T_SignerRemoved = EvmReader.Topic("SignerRemoved(address)");
    private static readonly string T_RoleGranted = EvmReader.Topic("RoleGranted(bytes32,address,address)");
    private static readonly string T_RoleRevoked = EvmReader.Topic("RoleRevoked(bytes32,address,address)");
    private static readonly string T_Paused = EvmReader.Topic("Paused(address)");
    private static readonly string T_Unpaused = EvmReader.Topic("Unpaused(address)");

    private static byte[] HexToBytes(string hex)
    {
        var clean = hex.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? hex[2..] : hex;
        var bytes = new byte[clean.Length / 2];
        for (var i = 0; i < bytes.Length; i++)
            bytes[i] = Convert.ToByte(clean.Substring(i * 2, 2), 16);
        return bytes;
    }

    private static string WordAddressAt(byte[] data, int word)
    {
        var off = word * 32 + 12;
        return data.Length < off + 20 ? string.Empty : "0x" + Convert.ToHexString(data.AsSpan(off, 20)).ToLowerInvariant();
    }

    private static string WordUintAt(byte[] data, int word)
    {
        var off = word * 32;
        if (data.Length < off + 32) return "0";
        var slice = data.AsSpan(off, 32).ToArray();
        var trimmed = slice.SkipWhile(b => b == 0).ToArray();
        if (trimmed.Length == 0) return "0";
        return new BigInteger(trimmed.Reverse().Concat(new byte[] { 0 }).ToArray()).ToString();
    }

    private static BridgeEventEvidence? DecodeBridgeLog(EvmReader.EthLogEntry log)
    {
        if (log.Topics.Length == 0) return null;
        var t0 = log.Topics[0];
        var ev = new BridgeEventEvidence { Kind = "Unknown", TxHash = log.TransactionHash, BlockNumber = log.BlockNumber };
        var data = HexToBytes(log.Data);
        var topicAddr = (int i) => log.Topics.Length > i && log.Topics[i].Length == 66
            ? "0x" + log.Topics[i][26..].ToLowerInvariant() : null;

        if (t0 == T_MintedFromLock)
        {
            ev.Kind = "MintedFromLock";
            ev.LockKey = log.Topics.Length > 1 ? log.Topics[1] : null;
            ev.OriginChainId = log.Topics.Length > 2 ? WordUintFromTopic(log.Topics[2]) : null;
            ev.LockId = log.Topics.Length > 3 ? WordUintFromTopic(log.Topics[3]) : null;
            ev.Wrapped = WordAddressAt(data, 0);
            ev.Recipient = WordAddressAt(data, 1);
            ev.Amount = WordUintAt(data, 2);
        }
        else if (t0 == T_BurnForUnlock)
        {
            ev.Kind = "BurnForUnlock";
            ev.BurnId = log.Topics.Length > 1 ? WordUintFromTopic(log.Topics[1]) : null;
            ev.Wrapped = topicAddr(2);
            ev.Signer = topicAddr(3); // burner indexed as 'wrapped','burner' topics — topic3 is burner
            ev.Account = topicAddr(3);
            ev.Amount = WordUintAt(data, 0);
            ev.OriginChainId = WordUintAt(data, 1);
        }
        else if (t0 == T_AssetRegistered)
        {
            ev.Kind = "AssetRegistered";
            ev.AssetKey = log.Topics.Length > 1 ? log.Topics[1] : null;
            ev.Wrapped = topicAddr(2);
            ev.OriginChainId = log.Topics.Length > 3 ? WordUintFromTopic(log.Topics[3]) : null;
            ev.OriginToken = WordAddressAt(data, 0);
        }
        else if (t0 == T_AssetEnabled)
        {
            ev.Kind = "AssetEnabled";
            ev.AssetKey = log.Topics.Length > 1 ? log.Topics[1] : null;
            ev.Enabled = data.Length >= 32 ? (WordUintAt(data, 0) == "1" ? "true" : "false") : null;
        }
        else if (t0 == T_FedThreshold)
        {
            ev.Kind = "FederationThresholdSet";
            ev.Threshold = WordUintAt(data, 0);
            ev.SignerCount = WordUintAt(data, 1);
        }
        else if (t0 == T_SignerAdded || t0 == T_SignerRemoved)
        {
            ev.Kind = t0 == T_SignerAdded ? "SignerAdded" : "SignerRemoved";
            ev.Signer = topicAddr(1);
        }
        else if (t0 == T_RoleGranted || t0 == T_RoleRevoked)
        {
            ev.Kind = t0 == T_RoleGranted ? "RoleGranted" : "RoleRevoked";
            ev.Role = log.Topics.Length > 1 ? log.Topics[1] : null;
            ev.Account = topicAddr(2);
            ev.Sender = topicAddr(3);
        }
        else if (t0 == T_Paused || t0 == T_Unpaused)
        {
            ev.Kind = t0 == T_Paused ? "Paused" : "Unpaused";
            ev.Account = topicAddr(1);
        }
        else return null;
        return ev;
    }

    private static string WordUintFromTopic(string topic)
    {
        var clean = topic.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? topic[2..] : topic;
        var bytes = Enumerable.Range(0, clean.Length / 2)
            .Select(i => Convert.ToByte(clean.Substring(i * 2, 2), 16)).ToArray();
        var trimmed = bytes.SkipWhile(b => b == 0).ToArray();
        if (trimmed.Length == 0) return "0";
        return new BigInteger(trimmed.Reverse().Concat(new byte[] { 0 }).ToArray()).ToString();
    }

    // ── Token mint/burn reconstruction from Transfer events ─────────────────

    private static readonly string T_Transfer = EvmReader.Topic("Transfer(address,address,uint256)");
    private static readonly string ZeroTopic = "0x" + new string('0', 64);

    private async Task<List<EvmReader.EthLogEntry>> ScanLogsIncrementalAsync(
        EvmReader reader, string cacheKey, string address, long fromBlock, long toBlock, string[]? topics)
    {
        var hasCached = _logScanCache.TryGetValue(cacheKey, out var cached);
        if (hasCached && cached.ToBlock >= toBlock)
            return cached.Logs;
        var merged = hasCached ? cached.Logs : [];
        var start = hasCached ? cached.ToBlock + 1 : fromBlock;
        if (start <= toBlock)
        {
            var fresh = await reader.GetLogsAsync(address, start, toBlock, topics);
            merged.AddRange(fresh);
            _logScanCache[cacheKey] = (merged, toBlock);
        }
        return merged;
    }

    private async Task AggregateTokenTransfersAsync(EvmReader reader, string chainKey, TokenEvidence te, long fromBlock, long toBlock)
    {
        // Mints: Transfer(from=0x0, to=*, amount)  -> topics [sig, zero]
        var mints = await ScanLogsIncrementalAsync(reader, $"tok:{chainKey}:{te.Address}:mints",
            te.Address, fromBlock, toBlock, [T_Transfer, ZeroTopic]);
        // Burns: Transfer(from=*, to=0x0, amount)  -> topics [sig, null, zero]
        var burns = await ScanLogsIncrementalAsync(reader, $"tok:{chainKey}:{te.Address}:burns",
            te.Address, fromBlock, toBlock, [T_Transfer, null, ZeroTopic]);

        BigInteger mintTotal = 0, burnTotal = 0;
        string? firstMintTx = null, lastMintTx = null;
        foreach (var l in mints.OrderBy(l => l.BlockNumber).ThenBy(l => l.LogIndex))
        {
            mintTotal += WordUintAt(HexToBytes(l.Data), 0) is { } s && BigInteger.TryParse(s, out var v) ? v : 0;
            firstMintTx ??= l.TransactionHash;
            lastMintTx = l.TransactionHash;
        }
        foreach (var l in burns)
        {
            if (BigInteger.TryParse(WordUintAt(HexToBytes(l.Data), 0), out var v)) burnTotal += v;
        }
        te.TransferMintCount = mints.Count.ToString();
        te.TransferMintTotal = mintTotal.ToString();
        te.TransferBurnCount = burns.Count.ToString();
        te.TransferBurnTotal = burnTotal.ToString();
        te.FirstMintTx = firstMintTx;
        te.LastMintTx = lastMintTx;
    }

    private async Task PublishChainError(ChainConfig c, string error)
    {
        var err = new ErrorEvent
        {
            ErrorCode = ErrorCodes.ReconMismatch,
            Message = $"MonetaryV2 evidence chain read failed [{c.Key}]: {error}",
            Component = "Monetary.V2.Evidence",
            Severity = ErrorSeverity.Error,
            Stack = error
        };
        try { await _publisher.PublishErrorAsync(err, ServiceBusTopics.InfrastructureErrors, CancellationToken.None); }
        catch (Exception ex) { _log.LogWarning(ex, "error publish failed"); }
    }

    // ── Derived views used by endpoints ─────────────────────────────────────

    /// <summary>Global canonical supply ledger (integer-safe strings, no float).</summary>
    public object BuildSupplyLedger(IReadOnlyList<ChainEvidence> snapshot)
    {
        var rowsByToken = new Dictionary<string, List<SupplyRow>>();
        foreach (var ch in snapshot)
        {
            var role = _chains.FirstOrDefault(c => c.Key == ch.ChainKey)?.Role ?? "unknown";
            foreach (var t in ch.Tokens.Where(t => t.InScope && t.Deployed &&
                     t.TotalSupply is not null && BigInteger.TryParse(t.TotalSupply, out _)))
            {
                if (!rowsByToken.TryGetValue(t.Key, out var list)) rowsByToken[t.Key] = list = [];
                var units = BigInteger.Parse(t.TotalSupply!);
                list.Add(new SupplyRow(ch.ChainKey, ch.ConfiguredChainId, role, t, units, ch.BlockNumber, ch.AsOfTimestamp));
            }
        }

        var ledger = rowsByToken.Select(kv =>
        {
            var canonical = kv.Value.Where(r => r.Role == "canonical")
                .Aggregate(BigInteger.Zero, (acc, r) => acc + r.SupplyUnits);
            var bridged = kv.Value.Where(r => r.Role == "bridged")
                .Aggregate(BigInteger.Zero, (acc, r) => acc + r.SupplyUnits);
            var other = kv.Value.Where(r => r.Role is not ("canonical" or "bridged"))
                .Aggregate(BigInteger.Zero, (acc, r) => acc + r.SupplyUnits);
            // Circulating supply = totalSupply minus configured non-circulating
            // balances (genesis reserves, protocol contracts, burn address).
            // Only summed over chains that could compute it; null when none can.
            var circRows = kv.Value.Where(r => r.Token.CirculatingSupply is not null &&
                                               BigInteger.TryParse(r.Token.CirculatingSupply, out _)).ToList();
            BigInteger? circulatingCanonical = circRows.Any(r => r.Role == "canonical")
                ? circRows.Where(r => r.Role == "canonical")
                    .Aggregate(BigInteger.Zero, (acc, r) => acc + BigInteger.Parse(r.Token.CirculatingSupply!))
                : null;
            return new
            {
                token = kv.Key,
                globalCanonicalSupply = canonical.ToString(),
                globalCirculatingSupply = circulatingCanonical?.ToString(),
                bridgedRepresentationSupply = bridged.ToString(),
                participantChainSupply = other.ToString(),
                byChain = kv.Value.Select(r => new
                {
                    chain = r.ChainKey,
                    chainId = r.ChainId,
                    chainRole = r.Role,
                    token = r.Token.Key,
                    contract = r.Token.Address,
                    totalSupply = r.Token.TotalSupply,
                    totalSupplyFormatted = r.Token.TotalSupplyFormatted,
                    circulatingSupply = r.Token.CirculatingSupply,
                    circulatingSupplyFormatted = r.Token.CirculatingSupplyFormatted,
                    nonCirculating = r.Token.NonCirculating.Count > 0 ? r.Token.NonCirculating : null,
                    blockNumber = r.BlockNumber,
                    asOf = r.AsOf
                }).ToList()
            };
        }).ToList();

        return new { generatedAt = DateTimeOffset.UtcNow, ledger, note = "Canonical supply counts role=canonical chains only. Bridged representations are reported separately; net-issuance reconciliation requires approved bridge accounting. globalCirculatingSupply excludes balances held by configured nonCirculating addresses (genesis/M0 reserves, protocol contracts, burn address) — it is the spendable-money view, not the issuance total." };
    }

    private sealed record SupplyRow(
        string ChainKey, long ChainId, string Role, TokenEvidence Token,
        BigInteger SupplyUnits, long? BlockNumber, DateTimeOffset AsOf);

    public object BuildBacking(IReadOnlyList<ChainEvidence> snapshot)
    {
        return snapshot.Select(ch => new
        {
            chain = ch.ChainKey,
            chainId = ch.ConfiguredChainId,
            chainIdText = ch.ChainIdText,
            nativeDenoms = ch.NativeDenoms,
            backings = ch.Backings.Select(b => new
            {
                b.Key, b.Address, b.Deployed, b.Label, b.CodeId, b.QueryKind,
                latestRoundId = b.LatestRoundId,
                reserveAmount = b.ReserveAmount,
                roundStatus = b.RoundStatus,
                roundBlockHeight = b.RoundBlockHeight,
                roundUpdatedAt = b.RoundUpdatedAt,
                b.Error
            }).ToList(),
            monetaryLayer = ch.Monetary?.Address,
            monetaryDeployed = ch.Monetary?.Deployed,
            abiVariant = ch.Monetary?.AbiVariant,
            paused = ch.Monetary?.Paused,
            m0SovereignReserves = ch.Monetary?.M0SovereignReserves,
            m1Circulating = ch.Monetary?.M1Circulating,
            reserveRatioBps = ch.Monetary?.ReserveRatioBps,
            reserveCoverageBps = ch.Monetary?.ReserveCoverageBps,
            mintableHeadroom = ch.Monetary?.MintableHeadroom,
            genesisSeedComplete = ch.Monetary?.GenesisSeedComplete,
            totalReserveUsd6 = ch.Monetary?.TotalReserveUsd6,
            freeReserveUsd6 = ch.Monetary?.FreeReserveUsd6,
            outstandingM1Usd6 = ch.Monetary?.OutstandingM1Usd6,
            outstandingM2Usd6 = ch.Monetary?.OutstandingM2Usd6,
            collateralizationBps = ch.Monetary?.CollateralizationBps,
            backingRatio = RatioString(ch.Monetary?.ReserveCoverageBps),
            error = ch.Monetary?.Error,
            blockNumber = ch.BlockNumber,
            asOf = ch.AsOfTimestamp
        }).ToList();
    }

    private static string? RatioString(string? coverageBps)
    {
        if (!BigInteger.TryParse(coverageBps, out var b)) return null;
        // reserveCoverage() returns type(uint256).max when M1 circulating is zero —
        // that sentinel is "undefined", not a real ratio.
        if (b <= BigInteger.Zero || b > BigInteger.Pow(10, 30)) return null;
        return EvmReader.FormatUnits(b, 4); // bps -> ratio with 4dp
    }

    public object BuildReconciliation(IReadOnlyList<ChainEvidence> snapshot)
    {
        // Aggregate bridge-locked balances per token key across all chains.
        var lockedByToken = new Dictionary<string, BigInteger>();
        foreach (var b in snapshot.SelectMany(c => c.Bridges))
        foreach (var (tk, raw) in b.LockedBalances)
        {
            if (!BigInteger.TryParse(raw, out var v)) continue;
            lockedByToken[tk] = lockedByToken.GetValueOrDefault(tk) + v;
        }

        // Bridge mint/burn attestation per token, keyed by wrapped/token contract address.
        // MintedFromLock proves a lock-mint occurred on the destination chain; it does NOT
        // prove the source-chain lock still exists — that remains a separate verification.
        var tokenAddressToKey = snapshot
            .SelectMany(ch => ch.Tokens.Where(t => t.InScope).Select(t => (ch, t)))
            .GroupBy(x => x.t.Address.ToLowerInvariant())
            .ToDictionary(g => g.Key, g => g.First().t.Key);
        var bridgeMintedByToken = new Dictionary<string, (BigInteger units, int count)>();
        var bridgeBurnedByToken = new Dictionary<string, BigInteger>();
        foreach (var b in snapshot.SelectMany(ch => ch.Bridges))
        foreach (var ev in b.Events)
        {
            if (ev.Wrapped is null || !tokenAddressToKey.TryGetValue(ev.Wrapped.ToLowerInvariant(), out var tk)) continue;
            if (ev.Kind == "MintedFromLock" && BigInteger.TryParse(ev.Amount, out var m) && m > 0)
            {
                var cur = bridgeMintedByToken.GetValueOrDefault(tk);
                bridgeMintedByToken[tk] = (cur.units + m, cur.count + 1);
            }
            else if (ev.Kind == "BurnForUnlock" && BigInteger.TryParse(ev.Amount, out var bu) && bu > 0)
            {
                bridgeBurnedByToken[tk] = bridgeBurnedByToken.GetValueOrDefault(tk) + bu;
            }
        }

        var tokenReports = snapshot
            .SelectMany(ch => ch.Tokens.Where(t => t.InScope).Select(t => new { ch, t }))
            .GroupBy(x => x.t.Key)
            .Select(g =>
            {
                var supplies = g.Select(x => new
                {
                    chain = x.ch.ChainKey,
                    role = _chains.FirstOrDefault(c => c.Key == x.ch.ChainKey)?.Role ?? "unknown",
                    supply = x.t.TotalSupplyFormatted ?? x.t.TotalSupply,
                    supplyUnits = BigInteger.TryParse(x.t.TotalSupply, out var u) ? u : BigInteger.Zero,
                    circulatingSupply = x.t.CirculatingSupplyFormatted ?? x.t.CirculatingSupply,
                    circulatingSupplyUnits = BigInteger.TryParse(x.t.CirculatingSupply, out var cu) ? cu : (BigInteger?)null,
                    contract = x.t.Address
                }).ToList();
                var distinct = supplies.Select(s => s.supply).Distinct().Count();
                var mirrored = supplies.Count > 1 && distinct == 1;
                var canonicalUnits = supplies.Where(s => s.role == "canonical")
                    .Aggregate(BigInteger.Zero, (acc, s) => acc + s.supplyUnits);
                var bridgedUnits = supplies.Where(s => s.role == "bridged")
                    .Aggregate(BigInteger.Zero, (acc, s) => acc + s.supplyUnits);
                var circCanonical = supplies.Where(s => s.role == "canonical" && s.circulatingSupplyUnits is not null).ToList();
                BigInteger? canonicalCircUnits = circCanonical.Count > 0
                    ? circCanonical.Aggregate(BigInteger.Zero, (acc, s) => acc + s.circulatingSupplyUnits!.Value)
                    : null;
                var lockedUnits = lockedByToken.GetValueOrDefault(g.Key);
                // Bridged supply exists but nothing is locked/burned on the canonical side
                // and canonical supply is zero -> possible unbacked representation.
                var unbackedBridged = canonicalUnits.IsZero && bridgedUnits > BigInteger.Zero && lockedUnits.IsZero;
                var bridgeMinted = bridgeMintedByToken.GetValueOrDefault(g.Key);
                var bridgeBurned = bridgeBurnedByToken.GetValueOrDefault(g.Key);
                // Supply provenance: how much of the bridged supply is attested by
                // MintedFromLock events vs. direct token mints with no bridge attestation.
                var bridgeAttested = bridgeMinted.units > BigInteger.Zero;
                var fullyBridgeAttested = bridgeAttested && bridgeMinted.units >= bridgedUnits;
                var status = unbackedBridged
                    ? fullyBridgeAttested
                        ? "REVIEW_REQUIRED_SOURCE_LOCK_UNVERIFIED"
                        : "REVIEW_REQUIRED_UNBACKED_BRIDGED_SUPPLY"
                    : mirrored ? "REVIEW_REQUIRED_IDENTICAL_SUPPLY_ACROSS_CHAINS" : "RECORDED";
                return new
                {
                    token = g.Key,
                    chains = supplies.Select(s => new { s.chain, s.role, s.supply, s.circulatingSupply, s.contract }).ToList(),
                    canonicalSupplyUnits = canonicalUnits.ToString(),
                    canonicalCirculatingSupplyUnits = canonicalCircUnits?.ToString(),
                    bridgedSupplyUnits = bridgedUnits.ToString(),
                    bridgeLockedUnits = lockedUnits.ToString(),
                    bridgeMintedUnits = bridgeMinted.units.ToString(),
                    bridgeMintedCount = bridgeMinted.count,
                    bridgeBurnedUnits = bridgeBurned.ToString(),
                    supplyProvenance = bridgeAttested
                        ? (fullyBridgeAttested
                            ? "FULLY_BRIDGE_ATTESTED — all bridged supply matches MintedFromLock events; source-chain lock still must be verified on the origin chain"
                            : "PARTIALLY_BRIDGE_ATTESTED — some bridged supply has MintedFromLock attestation; remainder was minted directly with no bridge event")
                        : bridgedUnits > BigInteger.Zero
                            ? "NO_BRIDGE_ATTESTATION — bridged-role supply exists but zero MintedFromLock events; supply was minted directly via token minter roles"
                            : "NO_BRIDGED_SUPPLY",
                    mirroredIdenticalSupply = mirrored,
                    unbackedBridgedSupply = unbackedBridged,
                    reconciliationStatus = status,
                    varianceNote = unbackedBridged
                        ? fullyBridgeAttested
                            ? "Bridged supply is fully attested by MintedFromLock events, but the source-chain (KoreChain) lock cannot be verified: canonical supply = 0 and configured bridge locked balances = 0. The registered originToken (0x4e46..74eb) returns NO_CODE on rpc.korenet.cloud. Requires KoreChain-side lock evidence or rpc endpoint correction before RECONCILED."
                            : "Bridged supply > 0 while canonical supply = 0, bridge locked balances = 0, and MintedFromLock events cover only part (or none) of it. Supply was issued by direct token mints, not the lock-mint bridge — requires governance ruling on canonical issuance location before RECONCILED."
                        : mirrored
                            ? "Identical totalSupply on multiple chains. If one chain is a bridged representation this may be correct lock-mint mirroring OR duplicate issuance — requires bridge ledger correlation before RECONCILED."
                            : null
                };
            }).ToList();

        return new
        {
            generatedAt = DateTimeOffset.UtcNow,
            globalInvariant = "GLOBAL_CANONICAL_SUPPLY = native circulating + legitimate bridged representations - locked/burned/non-circulating",
            tokenReports,
            bridgeLocks = snapshot.SelectMany(ch => ch.Bridges).Select(b => new
            {
                chain = b.ChainKey,
                bridge = b.BridgeAddress,
                locked = b.LockedBalances
            }).ToList()
        };
    }
}
