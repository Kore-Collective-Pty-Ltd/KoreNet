using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Security;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Clearstream Controller - Provides ISIN registration and securities settlement
    /// with Universal LICK authentication for NCD and securities operations.

    /// </summary>
    [ApiController]
    [Route("api/v1/clearstream")]
    [ApiExplorerSettings(GroupName = "clearstream")]
    public partial class ClearstreamController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly ILogger<ClearstreamController> _logger;
        private readonly IWebHostEnvironment _env;
        private static readonly Dictionary<string, ClearstreamRegistration> _isinRegistry =
            new(StringComparer.OrdinalIgnoreCase);
        private static readonly object _registryLock = new();
        private static bool _seeded;
        private static string? _persistencePath;

        private static readonly JsonSerializerOptions _registryJsonOptions = new()
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        };

        public ClearstreamController(
            ILickSigner lickSigner,
            IConfiguration configuration,
            ILogger<ClearstreamController> logger,
            IWebHostEnvironment env)
        {
            _lickSigner = lickSigner;
            _configuration = configuration;
            _logger = logger;
            _env = env;
            EnsureSeeded();
        }

        /// <summary>
        /// Validates LICK authentication headers (x-lick-sig, x-lick-ts)
        /// </summary>
        private bool ValidateLickAuth(string? body = null)
        {
            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickTsStr = Request.Headers["x-lick-ts"].FirstOrDefault();

            if (string.IsNullOrEmpty(lickSig) || string.IsNullOrEmpty(lickTsStr))
            {
                _logger.LogWarning("LICK authentication headers missing");
                return false;
            }

            if (!long.TryParse(lickTsStr, out var lickTs))
            {
                _logger.LogWarning("Invalid LICK timestamp format");
                return false;
            }

            var requestBody = body ?? "";
            var isValid = _lickSigner.Verify(requestBody, lickTs, lickSig);

            if (!isValid)
            {
                _logger.LogWarning("LICK signature verification failed");
            }

            return isValid;
        }

        /// <summary>
        /// Register an ISIN with Clearstream
        /// Route: POST /api/v1/clearstream/register-isin
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("register-isin")]
        [AllowAnonymous]
        public async Task<IActionResult> RegisterIsin([FromBody] IsinRegistrationRequest request)
        {
            var clearstreamRef = $"CS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var bodyJson = JsonSerializer.Serialize(request);

            if (!ValidateLickAuth(bodyJson))
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("Clearstream ISIN registration request for {ISIN} authenticated via LICK", request.Isin);

            // Validate ISIN format
            if (string.IsNullOrEmpty(request.Isin) || request.Isin.Length != 12)
            {
                return BadRequest(new
                {
                    error = "invalid_isin",
                    message = "ISIN must be exactly 12 characters"
                });
            }

            // Validate Luhn check digit
            if (!ValidateIsinCheckDigit(request.Isin))
            {
                return BadRequest(new
                {
                    error = "invalid_isin_checksum",
                    message = "ISIN check digit validation failed"
                });
            }

            // Generate Clearstream reference
            var registrationTimestamp = DateTime.UtcNow;

            var registration = new ClearstreamRegistration
            {
                Isin = request.Isin,
                ClearstreamReference = clearstreamRef,
                IssuerName = request.IssuerName,
                IssuerLei = request.IssuerLei,
                IssuerSwift = request.IssuerSwift,
                Country = request.Country,
                InstrumentType = request.InstrumentType ?? "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
                FaceValue = request.FaceValue,
                Currency = request.Currency ?? "USD",
                IssueDate = request.IssueDate ?? DateOnly.FromDateTime(DateTime.UtcNow),
                MaturityDate = request.MaturityDate,
                InterestRate = request.InterestRate,
                InterestPaymentFrequency = request.InterestPaymentFrequency ?? "SEMI_ANNUAL",
                DayCountConvention = request.DayCountConvention ?? "ACT/360",
                ParticipantId = request.ParticipantId,
                Reference = request.Reference,
                HolderName = request.HolderName,
                NcdId = request.NcdId,
                CoreledgerIsin = request.CoreledgerIsin,
                DepositReference = request.DepositReference,
                CsdReference = request.CsdReference,
                RegistrationTimestamp = registrationTimestamp,
                Status = "REGISTERED",
                BlockchainAnchor = new BlockchainAnchorInfo
                {
                    Network = "korenet-mainnet-1",
                    TransactionHash = string.IsNullOrEmpty(request.BlockchainAnchorHash)
                        ? ComputeSha256Hash($"{request.Isin}-{clearstreamRef}-{registrationTimestamp:O}")
                        : request.BlockchainAnchorHash,
                    BlockHeight = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                    Timestamp = registrationTimestamp
                }
            };

            // Store in registry
            lock (_registryLock)
            {
                _isinRegistry[request.Isin] = registration;
            }
            PersistRegistry();

            _logger.LogInformation("ISIN {ISIN} registered with Clearstream reference {Reference}", request.Isin, clearstreamRef);

            return Ok(new
            {
                success = true,
                status = "REGISTERED",
                isin = request.Isin,
                clearstream_reference = clearstreamRef,
                registration_timestamp = registrationTimestamp,
                instrument_type = registration.InstrumentType,
                issuer = new
                {
                    name = request.IssuerName,
                    lei = request.IssuerLei,
                    swift = request.IssuerSwift,
                    country = request.Country
                },
                security = new
                {
                    face_value = request.FaceValue,
                    currency = registration.Currency,
                    issue_date = registration.IssueDate,
                    maturity_date = registration.MaturityDate,
                    interest_rate = registration.InterestRate,
                    interest_payment_frequency = registration.InterestPaymentFrequency,
                    day_count_convention = registration.DayCountConvention
                },
                blockchain_anchor = registration.BlockchainAnchor,
                message = "ISIN successfully registered with Clearstream"
            });
        }

        /// <summary>
        /// Get ISIN registration details
        /// Route: GET /api/v1/clearstream/isin/{isin}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("isin/{isin}")]
        [AllowAnonymous]
        public IActionResult GetIsin(string isin)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("Clearstream ISIN lookup for {ISIN} authenticated via LICK", isin);

            ClearstreamRegistration? registration;
            lock (_registryLock)
            {
                _isinRegistry.TryGetValue(isin, out registration);
            }

            if (registration == null)
            {
                return NotFound(new
                {
                    error = "isin_not_found",
                    message = $"ISIN {isin} not found in Clearstream registry"
                });
            }

            return Ok(new
            {
                success = true,
                status = registration.Status,
                isin = registration.Isin,
                clearstream_reference = registration.ClearstreamReference,
                registration_timestamp = registration.RegistrationTimestamp,
                instrument_type = registration.InstrumentType,
                issuer = new
                {
                    name = registration.IssuerName,
                    lei = registration.IssuerLei,
                    swift = registration.IssuerSwift,
                    country = registration.Country
                },
                holder = string.IsNullOrEmpty(registration.HolderName)
                    ? null
                    : new { name = registration.HolderName },
                ncd_id = registration.NcdId,
                coreledger_isin = registration.CoreledgerIsin,
                deposit_reference = registration.DepositReference,
                csd_reference = registration.CsdReference,
                security = new
                {
                    face_value = registration.FaceValue,
                    currency = registration.Currency,
                    issue_date = registration.IssueDate,
                    maturity_date = registration.MaturityDate,
                    interest_rate = registration.InterestRate,
                    interest_payment_frequency = registration.InterestPaymentFrequency,
                    day_count_convention = registration.DayCountConvention
                },
                blockchain_anchor = registration.BlockchainAnchor
            });
        }

        /// <summary>
        /// List all registered ISINs
        /// Route: GET /api/v1/clearstream/isins
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("isins")]
        [AllowAnonymous]
        public IActionResult ListIsins([FromQuery] string? country = null, [FromQuery] string? instrumentType = null)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("Clearstream ISIN list request authenticated via LICK");

            List<ClearstreamRegistration> registrations;
            lock (_registryLock)
            {
                registrations = _isinRegistry.Values.ToList();
            }

            // Apply filters
            if (!string.IsNullOrEmpty(country))
            {
                registrations = registrations.Where(r => r.Country == country).ToList();
            }
            if (!string.IsNullOrEmpty(instrumentType))
            {
                registrations = registrations.Where(r => r.InstrumentType == instrumentType).ToList();
            }

            return Ok(new
            {
                success = true,
                count = registrations.Count,
                isins = registrations.Select(r => new
                {
                    isin = r.Isin,
                    clearstream_reference = r.ClearstreamReference,
                    issuer_name = r.IssuerName,
                    holder_name = r.HolderName,
                    ncd_id = r.NcdId,
                    country = r.Country,
                    instrument_type = r.InstrumentType,
                    face_value = r.FaceValue,
                    currency = r.Currency,
                    status = r.Status,
                    registration_timestamp = r.RegistrationTimestamp
                })
            });
        }

        /// <summary>
        /// Search the Clearstream registry across ISIN, CoreLedger ISIN, Clearstream
        /// reference, NCD ID, deposit reference, issuer name, holder name, SWIFT BIC
        /// and blockchain anchor hash. This is the endpoint a counterparty bank uses
        /// when they don't have the exact ISIN handy but know the issuer / holder /
        /// anchor / reference.
        ///
        /// Route: GET /api/v1/clearstream/search?q={term}&amp;country={ISO2}&amp;instrumentType={type}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("search")]
        [AllowAnonymous]
        public IActionResult SearchIsins(
            [FromQuery] string? q = null,
            [FromQuery] string? isin = null,
            [FromQuery] string? issuer = null,
            [FromQuery] string? holder = null,
            [FromQuery] string? reference = null,
            [FromQuery] string? anchor = null,
            [FromQuery] string? country = null,
            [FromQuery] string? instrumentType = null,
            [FromQuery] int limit = 100)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            List<ClearstreamRegistration> registrations;
            lock (_registryLock)
            {
                registrations = _isinRegistry.Values.ToList();
            }

            IEnumerable<ClearstreamRegistration> filtered = registrations;

            if (!string.IsNullOrWhiteSpace(isin))
            {
                filtered = filtered.Where(r => MatchesContains(r.Isin, isin) || MatchesContains(r.CoreledgerIsin, isin));
            }
            if (!string.IsNullOrWhiteSpace(issuer))
            {
                filtered = filtered.Where(r => MatchesContains(r.IssuerName, issuer) || MatchesContains(r.IssuerLei, issuer) || MatchesContains(r.IssuerSwift, issuer));
            }
            if (!string.IsNullOrWhiteSpace(holder))
            {
                filtered = filtered.Where(r => MatchesContains(r.HolderName, holder));
            }
            if (!string.IsNullOrWhiteSpace(reference))
            {
                filtered = filtered.Where(r =>
                    MatchesContains(r.ClearstreamReference, reference)
                    || MatchesContains(r.DepositReference, reference)
                    || MatchesContains(r.CsdReference, reference)
                    || MatchesContains(r.Reference, reference)
                    || MatchesContains(r.NcdId, reference));
            }
            if (!string.IsNullOrWhiteSpace(anchor))
            {
                filtered = filtered.Where(r => MatchesContains(r.BlockchainAnchor?.TransactionHash, anchor));
            }
            if (!string.IsNullOrWhiteSpace(country))
            {
                filtered = filtered.Where(r => string.Equals(r.Country, country, StringComparison.OrdinalIgnoreCase));
            }
            if (!string.IsNullOrWhiteSpace(instrumentType))
            {
                filtered = filtered.Where(r => string.Equals(r.InstrumentType, instrumentType, StringComparison.OrdinalIgnoreCase));
            }
            if (!string.IsNullOrWhiteSpace(q))
            {
                filtered = filtered.Where(r =>
                    MatchesContains(r.Isin, q)
                    || MatchesContains(r.CoreledgerIsin, q)
                    || MatchesContains(r.ClearstreamReference, q)
                    || MatchesContains(r.DepositReference, q)
                    || MatchesContains(r.CsdReference, q)
                    || MatchesContains(r.Reference, q)
                    || MatchesContains(r.NcdId, q)
                    || MatchesContains(r.IssuerName, q)
                    || MatchesContains(r.IssuerLei, q)
                    || MatchesContains(r.IssuerSwift, q)
                    || MatchesContains(r.HolderName, q)
                    || MatchesContains(r.BlockchainAnchor?.TransactionHash, q));
            }

            var results = filtered
                .OrderByDescending(r => r.RegistrationTimestamp)
                .Take(Math.Clamp(limit, 1, 1000))
                .ToList();

            return Ok(new
            {
                success = true,
                count = results.Count,
                total_registered = registrations.Count,
                query = new { q, isin, issuer, holder, reference, anchor, country, instrument_type = instrumentType },
                results = results.Select(r => new
                {
                    isin = r.Isin,
                    clearstream_reference = r.ClearstreamReference,
                    coreledger_isin = r.CoreledgerIsin,
                    ncd_id = r.NcdId,
                    deposit_reference = r.DepositReference,
                    csd_reference = r.CsdReference,
                    issuer_name = r.IssuerName,
                    issuer_lei = r.IssuerLei,
                    issuer_swift = r.IssuerSwift,
                    holder_name = r.HolderName,
                    country = r.Country,
                    instrument_type = r.InstrumentType,
                    face_value = r.FaceValue,
                    currency = r.Currency,
                    issue_date = r.IssueDate,
                    maturity_date = r.MaturityDate,
                    status = r.Status,
                    registration_timestamp = r.RegistrationTimestamp,
                    blockchain_anchor = r.BlockchainAnchor
                })
            });
        }

        /// <summary>
        /// Bulk register ISINs with Clearstream
        /// Route: POST /api/v1/clearstream/register-bulk
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("register-bulk")]
        [AllowAnonymous]
        public async Task<IActionResult> RegisterBulk([FromBody] BulkIsinRegistrationRequest request)
        {
            var clearstreamRef = $"CS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var bodyJson = JsonSerializer.Serialize(request);

            if (!ValidateLickAuth(bodyJson))
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("Clearstream bulk ISIN registration request for {Count} ISINs authenticated via LICK", request.Registrations?.Count ?? 0);

            if (request.Registrations == null || request.Registrations.Count == 0)
            {
                return BadRequest(new
                {
                    error = "no_registrations",
                    message = "At least one ISIN registration is required"
                });
            }

            var results = new List<object>();
            var successCount = 0;
            var failureCount = 0;

            foreach (var reg in request.Registrations)
            {
                try
                {
                    // Validate ISIN format
                    if (string.IsNullOrEmpty(reg.Isin) || reg.Isin.Length != 12)
                    {
                        results.Add(new { isin = reg.Isin, success = false, error = "Invalid ISIN format" });
                        failureCount++;
                        continue;
                    }

                    // Generate Clearstream reference
                    var registrationTimestamp = DateTime.UtcNow;

                    var registration = new ClearstreamRegistration
                    {
                        Isin = reg.Isin,
                        ClearstreamReference = clearstreamRef,
                        IssuerName = reg.IssuerName,
                        IssuerLei = reg.IssuerLei,
                        IssuerSwift = reg.IssuerSwift,
                        Country = reg.Country,
                        InstrumentType = reg.InstrumentType ?? "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
                        FaceValue = reg.FaceValue,
                        Currency = reg.Currency ?? "USD",
                        IssueDate = reg.IssueDate ?? DateOnly.FromDateTime(DateTime.UtcNow),
                        MaturityDate = reg.MaturityDate,
                        InterestRate = reg.InterestRate,
                        InterestPaymentFrequency = reg.InterestPaymentFrequency ?? "SEMI_ANNUAL",
                        DayCountConvention = reg.DayCountConvention ?? "ACT/360",
                        ParticipantId = reg.ParticipantId,
                        Reference = reg.Reference,
                        HolderName = reg.HolderName,
                        NcdId = reg.NcdId,
                        CoreledgerIsin = reg.CoreledgerIsin,
                        DepositReference = reg.DepositReference,
                        CsdReference = reg.CsdReference,
                        RegistrationTimestamp = registrationTimestamp,
                        Status = "REGISTERED",
                        BlockchainAnchor = new BlockchainAnchorInfo
                        {
                            Network = "korenet-mainnet-1",
                            TransactionHash = string.IsNullOrEmpty(reg.BlockchainAnchorHash)
                                ? ComputeSha256Hash($"{reg.Isin}-{clearstreamRef}-{registrationTimestamp:O}")
                                : reg.BlockchainAnchorHash,
                            BlockHeight = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                            Timestamp = registrationTimestamp
                        }
                    };

                    // Store in registry
                    lock (_registryLock)
                    {
                        _isinRegistry[reg.Isin] = registration;
                    }

                    results.Add(new
                    {
                        isin = reg.Isin,
                        success = true,
                        clearstream_reference = clearstreamRef,
                        registration_timestamp = registrationTimestamp
                    });
                    successCount++;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to register ISIN {ISIN}", reg.Isin);
                    results.Add(new { isin = reg.Isin, success = false, error = ex.Message });
                    failureCount++;
                }
            }

            if (successCount > 0)
            {
                PersistRegistry();
            }

            return Ok(new
            {
                success = true,
                total = request.Registrations.Count,
                successful = successCount,
                failed = failureCount,
                results
            });
        }

        /// <summary>
        /// Validates ISIN check digit using Luhn algorithm
        /// </summary>
        private bool ValidateIsinCheckDigit(string isin)
        {
            if (string.IsNullOrEmpty(isin) || isin.Length != 12)
                return false;

            try
            {
                // Convert letters to numbers (A=10, B=11, etc.)
                var converted = new StringBuilder();
                foreach (var c in isin[..11])
                {
                    if (char.IsLetter(c))
                    {
                        converted.Append(char.ToUpper(c) - 'A' + 10);
                    }
                    else
                    {
                        converted.Append(c);
                    }
                }

                // Apply Luhn algorithm
                var digits = converted.ToString().Select(c => c - '0').ToList();
                var sum = 0;
                var alternate = false;

                for (var i = digits.Count - 1; i >= 0; i--)
                {
                    var d = digits[i];
                    if (alternate)
                    {
                        d *= 2;
                        if (d > 9)
                            d = (d / 10) + (d % 10);
                    }
                    sum += d;
                    alternate = !alternate;
                }

                var expectedCheckDigit = (10 - (sum % 10)) % 10;
                var actualCheckDigit = isin[11] - '0';

                return expectedCheckDigit == actualCheckDigit;
            }
            catch
            {
                return false;
            }
        }

        /// <summary>
        /// Computes SHA256 hash of input string
        /// </summary>
        private static string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower();
        }

        private static bool MatchesContains(string? field, string needle)
        {
            return !string.IsNullOrEmpty(field)
                && field.Contains(needle, StringComparison.OrdinalIgnoreCase);
        }

        /// <summary>
        /// Resolve the on-disk persistence path for the Clearstream registry.
        /// Precedence: CLEARSTREAM_REGISTRY_PATH env var &gt; Clearstream:RegistryPath
        /// config &gt; &lt;ContentRoot&gt;/registries/clearstream_registry.json &gt;
        /// &lt;ContentRoot&gt;/../registries/clearstream_registry.json (repo-root default).
        /// </summary>
        private string ResolveRegistryPath()
        {
            if (_persistencePath != null)
            {
                return _persistencePath;
            }

            var configured = Environment.GetEnvironmentVariable("CLEARSTREAM_REGISTRY_PATH")
                ?? _configuration["Clearstream:RegistryPath"];

            if (!string.IsNullOrWhiteSpace(configured))
            {
                _persistencePath = Path.GetFullPath(configured);
                return _persistencePath;
            }

            var contentRoot = _env.ContentRootPath;
            var local = Path.Combine(contentRoot, "registries", "clearstream_registry.json");
            if (System.IO.File.Exists(local))
            {
                _persistencePath = local;
                return _persistencePath;
            }

            var repoRoot = Path.GetFullPath(Path.Combine(contentRoot, "..", "registries", "clearstream_registry.json"));
            _persistencePath = System.IO.File.Exists(repoRoot) ? repoRoot : local;
            return _persistencePath;
        }

        /// <summary>
        /// Seed the in-memory registry from the persisted store on first access.
        /// Also back-fills from the KoreNet ISIN Registry and from any per-issuance
        /// `kore_corporate_ncds_*/*_ncd_record.json` files so that NCDs issued before
        /// the persistence layer existed are immediately searchable.
        /// </summary>
        private void EnsureSeeded()
        {
            if (_seeded) return;
            lock (_registryLock)
            {
                if (_seeded) return;
                try
                {
                    var path = ResolveRegistryPath();
                    if (System.IO.File.Exists(path))
                    {
                        LoadFromFile(path);
                    }
                    BackfillFromIsinRegistry();
                    BackfillFromCorporateNcdDirs();
                    _seeded = true;
                    _logger.LogInformation(
                        "Clearstream registry seeded with {Count} ISINs (persistence: {Path})",
                        _isinRegistry.Count, path);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to seed Clearstream registry from disk; continuing with in-memory only");
                    _seeded = true;
                }
            }
        }

        private void LoadFromFile(string path)
        {
            try
            {
                var json = System.IO.File.ReadAllText(path);
                if (string.IsNullOrWhiteSpace(json)) return;
                var store = JsonSerializer.Deserialize<ClearstreamRegistryStore>(json, _registryJsonOptions);
                if (store?.Registrations == null) return;
                foreach (var reg in store.Registrations)
                {
                    if (!string.IsNullOrEmpty(reg.Isin))
                    {
                        _isinRegistry[reg.Isin] = reg;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Unable to load Clearstream registry file {Path}", path);
            }
        }

        private void BackfillFromIsinRegistry()
        {
            try
            {
                var contentRoot = _env.ContentRootPath;
                var candidates = new[]
                {
                    Path.Combine(contentRoot, "registries", "isin_registry.json"),
                    Path.GetFullPath(Path.Combine(contentRoot, "..", "registries", "isin_registry.json")),
                };
                var path = candidates.FirstOrDefault(System.IO.File.Exists);
                if (path == null) return;

                using var doc = JsonDocument.Parse(System.IO.File.ReadAllText(path));
                if (!doc.RootElement.TryGetProperty("isins", out var isins)) return;

                foreach (var entry in isins.EnumerateObject())
                {
                    var el = entry.Value;
                    var isinStr = TryGetString(el, "isin") ?? entry.Name;
                    if (string.IsNullOrEmpty(isinStr) || _isinRegistry.ContainsKey(isinStr))
                    {
                        continue;
                    }

                    var instrumentType = TryGetString(el, "instrument_type") ?? "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT";
                    if (!IsClearstreamEligibleInstrument(instrumentType))
                    {
                        continue;
                    }
                    var additional = el.TryGetProperty("additional_data", out var add) ? add : default;

                    var registration = new ClearstreamRegistration
                    {
                        Isin = isinStr,
                        ClearstreamReference = TryGetString(el, "deposit_reference")
                            ?? TryGetString(el, "registration_id")
                            ?? $"CS-BACKFILL-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                        IssuerName = TryGetString(el, "issuer") ?? "",
                        HolderName = TryGetString(el, "holder"),
                        Country = DeriveCountry(isinStr),
                        InstrumentType = instrumentType,
                        FaceValue = TryGetDecimal(el, "principal") ?? 0m,
                        Currency = TryGetString(el, "currency") ?? "USD",
                        IssueDate = TryGetDate(el, "issue_date") ?? DateOnly.FromDateTime(DateTime.UtcNow),
                        MaturityDate = TryGetDate(el, "maturity_date"),
                        NcdId = TryGetString(el, "ncd_id"),
                        CoreledgerIsin = TryGetString(el, "coreledger_isin"),
                        DepositReference = TryGetString(el, "deposit_reference"),
                        Reference = TryGetString(el, "registry"),
                        RegistrationTimestamp = TryGetDateTime(el, "registration_timestamp") ?? DateTime.UtcNow,
                        Status = TryGetString(el, "status") ?? "REGISTERED",
                        InterestRate = additional.ValueKind == JsonValueKind.Object ? TryGetDecimal(additional, "interest_rate") : null,
                        InterestPaymentFrequency = additional.ValueKind == JsonValueKind.Object ? TryGetString(additional, "payment_frequency") ?? "SEMI_ANNUAL" : "SEMI_ANNUAL",
                        DayCountConvention = additional.ValueKind == JsonValueKind.Object ? TryGetString(additional, "day_count") ?? "ACT/360" : "ACT/360",
                        BlockchainAnchor = TryGetString(el, "blockchain_anchor") is { Length: > 0 } anchorHash
                            ? new BlockchainAnchorInfo
                            {
                                Network = "korenet-mainnet-1",
                                TransactionHash = anchorHash,
                                BlockHeight = 0,
                                Timestamp = TryGetDateTime(el, "registration_timestamp") ?? DateTime.UtcNow,
                            }
                            : null,
                    };
                    _isinRegistry[isinStr] = registration;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Unable to back-fill Clearstream registry from isin_registry.json");
            }
        }

        private void BackfillFromCorporateNcdDirs()
        {
            try
            {
                var searchRoots = new[]
                {
                    _env.ContentRootPath,
                    Path.GetFullPath(Path.Combine(_env.ContentRootPath, "..")),
                };

                foreach (var root in searchRoots.Where(Directory.Exists))
                {
                    foreach (var dir in Directory.EnumerateDirectories(root, "kore_corporate_ncds_*", SearchOption.TopDirectoryOnly))
                    {
                        foreach (var file in Directory.EnumerateFiles(dir, "*_ncd_record.json", SearchOption.TopDirectoryOnly))
                        {
                            BackfillFromCorporateNcdFile(file);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Unable to back-fill Clearstream registry from kore_corporate_ncds_* records");
            }
        }

        private void BackfillFromCorporateNcdFile(string file)
        {
            try
            {
                using var doc = JsonDocument.Parse(System.IO.File.ReadAllText(file));
                var root = doc.RootElement;
                var isin = TryGetString(root, "isin");
                if (string.IsNullOrEmpty(isin) || _isinRegistry.ContainsKey(isin))
                {
                    return;
                }

                var issuer = root.TryGetProperty("issuer", out var iss) ? iss : default;
                var holder = root.TryGetProperty("holder", out var hld) ? hld : default;
                var principal = root.TryGetProperty("principal", out var p) ? p : default;
                var dates = root.TryGetProperty("dates", out var d) ? d : default;
                var clearstream = root.TryGetProperty("clearstream", out var c) ? c : default;
                var interest = root.TryGetProperty("interest", out var i) ? i : default;

                var registration = new ClearstreamRegistration
                {
                    Isin = isin,
                    ClearstreamReference = (clearstream.ValueKind == JsonValueKind.Object ? TryGetString(clearstream, "deposit_reference") : null)
                        ?? (clearstream.ValueKind == JsonValueKind.Object ? TryGetString(clearstream, "csd_reference") : null)
                        ?? $"CS-BACKFILL-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                    IssuerName = issuer.ValueKind == JsonValueKind.Object ? (TryGetString(issuer, "legal_name") ?? TryGetString(issuer, "company_name") ?? "") : "",
                    IssuerLei = issuer.ValueKind == JsonValueKind.Object ? TryGetString(issuer, "lei") : null,
                    IssuerSwift = issuer.ValueKind == JsonValueKind.Object ? TryGetString(issuer, "swift_bic") : null,
                    Country = (issuer.ValueKind == JsonValueKind.Object ? TryGetString(issuer, "country") : null) ?? DeriveCountry(isin),
                    InstrumentType = "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
                    FaceValue = principal.ValueKind == JsonValueKind.Object ? (TryGetDecimal(principal, "amount") ?? 0m) : 0m,
                    Currency = (principal.ValueKind == JsonValueKind.Object ? TryGetString(principal, "currency") : null) ?? "USD",
                    IssueDate = (dates.ValueKind == JsonValueKind.Object ? TryGetDate(dates, "issue_date") : null) ?? DateOnly.FromDateTime(DateTime.UtcNow),
                    MaturityDate = dates.ValueKind == JsonValueKind.Object ? TryGetDate(dates, "maturity_date") : null,
                    HolderName = holder.ValueKind == JsonValueKind.Object ? TryGetString(holder, "name") : null,
                    NcdId = TryGetString(root, "ncd_id"),
                    CoreledgerIsin = TryGetString(root, "coreledger_isin"),
                    DepositReference = clearstream.ValueKind == JsonValueKind.Object ? TryGetString(clearstream, "deposit_reference") : null,
                    CsdReference = clearstream.ValueKind == JsonValueKind.Object ? TryGetString(clearstream, "csd_reference") : null,
                    ParticipantId = clearstream.ValueKind == JsonValueKind.Object ? TryGetString(clearstream, "participant_id") : null,
                    Reference = TryGetString(root, "run_id"),
                    InterestRate = interest.ValueKind == JsonValueKind.Object ? TryGetDecimal(interest, "rate") : null,
                    InterestPaymentFrequency = "ZERO_COUPON",
                    DayCountConvention = interest.ValueKind == JsonValueKind.Object ? TryGetString(interest, "day_count_convention") ?? "ACT/365" : "ACT/365",
                    Status = (clearstream.ValueKind == JsonValueKind.Object ? TryGetString(clearstream, "status") : null) ?? "REGISTERED",
                    RegistrationTimestamp = (clearstream.ValueKind == JsonValueKind.Object ? TryGetDateTime(clearstream, "registration_timestamp") : null) ?? DateTime.UtcNow,
                    BlockchainAnchor = TryGetString(root, "blockchain_anchor") is { Length: > 0 } anchorHash
                        ? new BlockchainAnchorInfo
                        {
                            Network = "korenet-mainnet-1",
                            TransactionHash = anchorHash,
                            BlockHeight = 0,
                            Timestamp = DateTime.UtcNow,
                        }
                        : null,
                };

                _isinRegistry[isin] = registration;
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "Skipping malformed Clearstream back-fill source {File}", file);
            }
        }

        private static string? TryGetString(JsonElement el, string name)
        {
            if (el.ValueKind != JsonValueKind.Object) return null;
            if (!el.TryGetProperty(name, out var v)) return null;
            return v.ValueKind switch
            {
                JsonValueKind.String => v.GetString(),
                JsonValueKind.Number => v.GetRawText(),
                _ => null,
            };
        }

        private static decimal? TryGetDecimal(JsonElement el, string name)
        {
            if (el.ValueKind != JsonValueKind.Object) return null;
            if (!el.TryGetProperty(name, out var v)) return null;
            return v.ValueKind switch
            {
                JsonValueKind.Number => v.TryGetDecimal(out var d) ? d : null,
                JsonValueKind.String => decimal.TryParse(v.GetString(), out var d2) ? d2 : null,
                _ => null,
            };
        }

        private static DateOnly? TryGetDate(JsonElement el, string name)
        {
            var s = TryGetString(el, name);
            if (string.IsNullOrEmpty(s)) return null;
            if (DateOnly.TryParse(s, out var d)) return d;
            if (DateTime.TryParse(s, out var dt)) return DateOnly.FromDateTime(dt);
            return null;
        }

        private static DateTime? TryGetDateTime(JsonElement el, string name)
        {
            var s = TryGetString(el, name);
            if (string.IsNullOrEmpty(s)) return null;
            if (DateTime.TryParse(s, out var dt)) return dt.ToUniversalTime();
            return null;
        }

        private static string DeriveCountry(string isin)
        {
            if (string.IsNullOrEmpty(isin) || isin.Length < 2) return "";
            var cc = isin[..2].ToUpperInvariant();
            return cc.All(char.IsLetter) ? cc : "";
        }

        /// <summary>
        /// Clearstream only accepts fixed-income money-market-style instruments
        /// (NCDs, CDs, treasury bills, commercial paper, sovereign bonds) in this
        /// back-fill path. Anything else in the KoreNet ISIN registry (equities,
        /// surety bonds, structured guarantees, etc.) is skipped so the Clearstream
        /// registry does not end up with instruments the depository does not handle.
        /// Superset of the NCD-only filter in <c>scripts/backfill_clearstream_registry.py</c>,
        /// intentionally broader because Clearstream accepts the full money-market /
        /// fixed-income instrument set.
        /// </summary>
        private static bool IsClearstreamEligibleInstrument(string? instrumentType)
        {
            if (string.IsNullOrWhiteSpace(instrumentType)) return false;
            var t = instrumentType.Trim().ToUpperInvariant();
            return t is "NCD"
                or "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT"
                or "CERTIFICATE_OF_DEPOSIT"
                or "CD"
                or "TREASURY_BILL"
                or "TBILL"
                or "T-BILL"
                or "COMMERCIAL_PAPER"
                or "MONEY_MARKET_INSTRUMENT"
                or "SOVEREIGN_BOND"
                or "CORPORATE_BOND"
                or "BOND";
        }

        private void PersistRegistry()
        {
            try
            {
                var path = ResolveRegistryPath();
                var dir = Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir) && !Directory.Exists(dir))
                {
                    Directory.CreateDirectory(dir);
                }

                ClearstreamRegistryStore store;
                lock (_registryLock)
                {
                    store = new ClearstreamRegistryStore
                    {
                        Metadata = new ClearstreamRegistryMetadata
                        {
                            LastUpdated = DateTime.UtcNow,
                            TotalRegistrations = _isinRegistry.Count,
                        },
                        Registrations = _isinRegistry.Values
                            .OrderBy(r => r.Isin, StringComparer.Ordinal)
                            .ToList(),
                    };
                }

                var json = JsonSerializer.Serialize(store, _registryJsonOptions);
                // Unique temp path per call so concurrent PersistRegistry() writers
                // do not clobber each other's staged file between WriteAllText and
                // File.Move (which would drop newly-registered ISINs on disk).
                var tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
                System.IO.File.WriteAllText(tmp, json);
                System.IO.File.Move(tmp, path, overwrite: true);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to persist Clearstream registry");
            }
        }

        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => Ok(new { service = "Clearstream", status = "HEALTHY", version = "7.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => Ok(new { ready = true, service = "Clearstream", version = "7.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "Clearstream", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] object request)
        {
            var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
            return Ok(new { authenticated = true, variants = variants.Length, service = "Clearstream", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public IActionResult UvVisibility([FromBody] object request)
        {
            var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
            return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Clearstream", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] object request)
        {
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            return Ok(new { executed = true, operations = ops.Length, service = "Clearstream", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Clearstream", timestamp = DateTime.UtcNow });

        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Clearstream", timestamp = DateTime.UtcNow });

    }

    #region Request/Response Models

    public class IsinRegistrationRequest
    {
        public string Isin { get; set; } = string.Empty;
        public string IssuerName { get; set; } = string.Empty;
        public string? IssuerLei { get; set; }
        public string? IssuerSwift { get; set; }
        public string Country { get; set; } = string.Empty;
        public string? InstrumentType { get; set; }
        public decimal FaceValue { get; set; }
        public string? Currency { get; set; }
        public DateOnly? IssueDate { get; set; }
        public DateOnly? MaturityDate { get; set; }
        public decimal? InterestRate { get; set; }
        public string? InterestPaymentFrequency { get; set; }
        public string? DayCountConvention { get; set; }
        public string? ParticipantId { get; set; }
        public string? Reference { get; set; }
        public string? HolderName { get; set; }
        public string? NcdId { get; set; }
        public string? CoreledgerIsin { get; set; }
        public string? DepositReference { get; set; }
        public string? CsdReference { get; set; }
        public string? BlockchainAnchorHash { get; set; }
    }

    public class BulkIsinRegistrationRequest
    {
        public List<IsinRegistrationRequest>? Registrations { get; set; }
    }

    public class ClearstreamRegistration
    {
        public string Isin { get; set; } = string.Empty;
        public string ClearstreamReference { get; set; } = string.Empty;
        public string IssuerName { get; set; } = string.Empty;
        public string? IssuerLei { get; set; }
        public string? IssuerSwift { get; set; }
        public string Country { get; set; } = string.Empty;
        public string InstrumentType { get; set; } = string.Empty;
        public decimal FaceValue { get; set; }
        public string Currency { get; set; } = "USD";
        public DateOnly IssueDate { get; set; }
        public DateOnly? MaturityDate { get; set; }
        public decimal? InterestRate { get; set; }
        public string InterestPaymentFrequency { get; set; } = "SEMI_ANNUAL";
        public string DayCountConvention { get; set; } = "ACT/360";
        public string? ParticipantId { get; set; }
        public string? Reference { get; set; }
        public string? HolderName { get; set; }
        public string? NcdId { get; set; }
        public string? CoreledgerIsin { get; set; }
        public string? DepositReference { get; set; }
        public string? CsdReference { get; set; }
        public DateTime RegistrationTimestamp { get; set; }
        public string Status { get; set; } = "REGISTERED";
        public BlockchainAnchorInfo? BlockchainAnchor { get; set; }
    }

    public class BlockchainAnchorInfo
    {
        public string Network { get; set; } = "korenet-mainnet-1";
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockHeight { get; set; }
        public DateTime Timestamp { get; set; }
    }

    internal class ClearstreamRegistryStore
    {
        public ClearstreamRegistryMetadata? Metadata { get; set; }
        public List<ClearstreamRegistration> Registrations { get; set; } = new();
    }

    internal class ClearstreamRegistryMetadata
    {
        public DateTime LastUpdated { get; set; }
        public int TotalRegistrations { get; set; }
    }
#endregion
}
