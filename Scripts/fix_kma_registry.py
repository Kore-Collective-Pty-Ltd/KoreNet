p = "KMA.Module/Services/KMAAddressRegistryService.cs"
s = open(p, encoding="utf-8").read()

old_dicts = """        // In-memory cache for address lookups (in production, use Redis)
        private static readonly ConcurrentDictionary<string, KMAAddress> AddressCache = new();
        private static readonly ConcurrentDictionary<string, string> UsernameToAddressMap = new();
        private static readonly ConcurrentDictionary<string, List<string>> KoreIdToAddressesMap = new();
"""
assert old_dicts in s, "dicts"
s = s.replace(old_dicts, "")

old_ctor = """            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
"""
new_ctor = """            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            IMoneyVisibilityStore mvStore)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
            _mvStore = mvStore;
"""
assert old_ctor in s, "ctor"
s = s.replace(old_ctor, new_ctor)

s = s.replace(
    "        private readonly string _apiBaseUrl;",
    "        private readonly string _apiBaseUrl;\n        private readonly IMoneyVisibilityStore _mvStore;",
    1)

old_store = """                // Store in cache
                AddressCache[kmaAddress.ToLower()] = address;
                UsernameToAddressMap[request.Username.ToLower()] = kmaAddress.ToLower();

                if (!KoreIdToAddressesMap.ContainsKey(koreId))
                {
                    KoreIdToAddressesMap[koreId] = new List<string>();
                }
                KoreIdToAddressesMap[koreId].Add(kmaAddress.ToLower());

                // Persist to database via API
                await PersistAddressAsync(address, ct);
"""
new_store = """                // Persist to the durable registry first — a best-effort remote
                // write-through follows; a failed durable write fails the
                // registration rather than leaving a phantom address.
                var persisted = await _mvStore.RegisterAddressAsync(address, ct);
                if (!persisted)
                {
                    return new KMAAddressRegistrationResult
                    {
                        Success = false,
                        TraceId = traceId,
                        ErrorMessage = $"Username '{request.Username}' is already taken."
                    };
                }

                // Best-effort remote mirror
                await PersistAddressAsync(address, ct);
"""
assert old_store in s, "store"
s = s.replace(old_store, new_store)

old_res = """                // Check cache first
                if (AddressCache.TryGetValue(normalizedAddress, out var cachedAddress))
                {
                    return new KMAAddressResolutionResult
                    {
                        Success = true,
                        KmaAddress = cachedAddress.Address,
                        KoreId = cachedAddress.KoreId,
                        DisplayName = cachedAddress.DisplayName,
                        VaultId = cachedAddress.VaultId,
                        InfinityAccountId = cachedAddress.InfinityAccountId,
                        TreasuryId = cachedAddress.TreasuryId,
                        SupportedCurrencies = cachedAddress.SupportedCurrencies,
                        SupportedCryptos = cachedAddress.SupportedCryptos,
                        PreferredCurrency = cachedAddress.PreferredCurrency,
                        ResolvedAt = DateTime.UtcNow
                    };
                }

                // Try to fetch from database via API
                var address = await FetchAddressFromDatabaseAsync(normalizedAddress, ct);

                if (address != null)
                {
                    // Cache the result
                    AddressCache[normalizedAddress] = address;
"""
new_res = """                // Durable registry first — then remote fallback for
                // addresses registered before the durable store existed.
                var address = await _mvStore.GetAddressAsync(normalizedAddress, ct)
                    ?? await FetchAddressFromDatabaseAsync(normalizedAddress, ct);

                if (address != null)
                {
"""
assert old_res in s, "resolve"
s = s.replace(old_res, new_res)

old_avail = """        public Task<bool> IsAvailableAsync(string username, CancellationToken ct = default)
        {
            _logger.LogInformation("Checking availability for username: {Username}", username);

            var normalizedUsername = username.ToLower();

            // Check cache
            if (UsernameToAddressMap.ContainsKey(normalizedUsername))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }
"""
new_avail = """        public async Task<bool> IsAvailableAsync(string username, CancellationToken ct = default)
        {
            _logger.LogInformation("Checking availability for username: {Username}", username);

            var normalizedUsername = username.ToLower();

            // Durable registry check
            if (await _mvStore.IsUsernameTakenAsync(normalizedUsername, ct))
            {
                return false;
            }
"""
assert old_avail in s, "avail"
s = s.replace(old_avail, new_avail)

s = s.replace(
    """            return Task.FromResult(false); // Production: sync result wrapped
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }
""",
    """            return false;
            }

            return true;
        }
""")

old_gba = """            var normalizedAddress = NormalizeAddress(kmaAddress);

            if (AddressCache.TryGetValue(normalizedAddress, out var address))
            {
                return address;
            }

            return await FetchAddressFromDatabaseAsync(normalizedAddress, ct);
"""
new_gba = """            var normalizedAddress = NormalizeAddress(kmaAddress);

            return await _mvStore.GetAddressAsync(normalizedAddress, ct)
                ?? await FetchAddressFromDatabaseAsync(normalizedAddress, ct);
"""
assert old_gba in s, "gba"
s = s.replace(old_gba, new_gba)

old_gbk = """            _logger.LogInformation("Getting KMA address by KoreId: {KoreId}", koreId);

            // Check cache
            if (KoreIdToAddressesMap.TryGetValue(koreId, out var addresses) && addresses.Any())
            {
                var primaryAddress = addresses.First();
                if (AddressCache.TryGetValue(primaryAddress, out var address))
                {
                    return address;
                }
            }
"""
new_gbk = """            _logger.LogInformation("Getting KMA address by KoreId: {KoreId}", koreId);

            var stored = await _mvStore.GetAddressByKoreIdAsync(koreId, ct);
            if (stored != null)
            {
                return stored;
            }
"""
assert old_gbk in s, "gbk"
s = s.replace(old_gbk, new_gbk)

s = s.replace(
    """                    if (addressResponse != null)
                    {
                        AddressCache[addressResponse.Address.ToLower()] = addressResponse;
                        return addressResponse;
                    }
""",
    """                    if (addressResponse != null)
                    {
                        return addressResponse;
                    }
""")

old_gbu = """            var result = new List<KMAAddress>();

            // Check cache
            if (KoreIdToAddressesMap.TryGetValue(koreId, out var addresses))
            {
                foreach (var addr in addresses)
                {
                    if (AddressCache.TryGetValue(addr, out var address))
                    {
                        result.Add(address);
                    }
                }

                if (result.Any())
                {
                    return result;
                }
            }
"""
new_gbu = """            var result = await _mvStore.GetAddressesByUserAsync(koreId, ct);
            if (result.Any())
            {
                return result;
            }
"""
assert old_gbu in s, "gbu"
s = s.replace(old_gbu, new_gbu)

s = s.replace(
    """                        foreach (var address in addressList)
                        {
                            AddressCache[address.Address.ToLower()] = address;
                            result.Add(address);
                        }
""",
    """                        result.AddRange(addressList);
""")

open(p, "w", encoding="utf-8").write(s)
print("done")
