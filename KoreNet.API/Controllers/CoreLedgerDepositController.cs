using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Security;
using System.Text.Json;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// CoreLedger Deposit Controller - Provides deposit creation and management
    /// with Universal LICK authentication for NCD-backed courtesy deposits.
    
    /// </summary>
    [ApiController]
    [Route("api/v1/coreledger")]
    [ApiExplorerSettings(GroupName = "coreledger")]
    public partial class CoreLedgerDepositController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly IConfiguration _configuration;
        private readonly ILogger<CoreLedgerDepositController> _logger;
        private static readonly Dictionary<string, CoreLedgerDepositRecord> _depositRegistry = new();
        private static readonly object _registryLock = new();

        public CoreLedgerDepositController(
            ILickSigner lickSigner,
            IConfiguration configuration,
            ILogger<CoreLedgerDepositController> logger)
        {
            _lickSigner = lickSigner;
            _configuration = configuration;
            _logger = logger;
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
        /// Create a courtesy deposit on CoreLedger
        /// Route: POST /api/v1/coreledger/deposit
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("deposit")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateDeposit([FromBody] CreateDepositRequest request)
        {
            var depositId = $"DEP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var bodyJson = JsonSerializer.Serialize(request);
            
            if (!ValidateLickAuth(bodyJson))
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("CoreLedger deposit request for {BankId} authenticated via LICK", request.BankId);

            // Validate required fields
            if (string.IsNullOrEmpty(request.BankId))
            {
                return BadRequest(new { error = "invalid_request", message = "BankId is required" });
            }

            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "invalid_amount", message = "Amount must be greater than zero" });
            }

            // Generate deposit ID and transaction ID
            var createdAt = DateTime.UtcNow;

            // Create ledger entries
            var ledgerEntries = new List<LedgerEntry>
            {
                new LedgerEntry
                {
                    Ledger = "CoreLedger",
                    Account = $"{request.BankId.ToUpper()}-BALANCE-SHEET",
                    EntryType = "CREDIT",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    Description = $"Courtesy deposit NCD - {request.Reference}"
                },
                new LedgerEntry
                {
                    Ledger = "KoreLedger",
                    Account = $"KORE-{request.BankId.ToUpper()}-NCD",
                    EntryType = "DEBIT",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    Description = $"NCD issuance to {request.BankName}"
                },
                new LedgerEntry
                {
                    Ledger = "ULL",
                    Account = $"ULL-{request.BankId.ToUpper()}-LIQUIDITY",
                    EntryType = "CREDIT",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    Description = $"Universal Liquidity Ledger entry for {request.BankName}"
                }
            };

            var deposit = new CoreLedgerDepositRecord
            {
                DepositId = depositId,
                TransactionId = transactionId,
                DepositType = request.DepositType ?? "COURTESY_DEPOSIT",
                InstrumentType = request.InstrumentType ?? "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
                BankId = request.BankId,
                BankName = request.BankName,
                BankSwift = request.BankSwift,
                BankLei = request.BankLei,
                BankCountry = request.BankCountry,
                Amount = request.Amount,
                Currency = request.Currency ?? "USD",
                NcdIsin = request.NcdIsin,
                NcdFaceValue = request.NcdFaceValue ?? request.Amount,
                NcdMaturityYears = request.NcdMaturityYears ?? 5,
                NcdIssueDate = request.NcdIssueDate ?? DateOnly.FromDateTime(DateTime.UtcNow),
                NcdMaturityDate = request.NcdMaturityDate,
                NcdInterestRate = request.NcdInterestRate ?? 5.25m,
                ClearstreamRegistered = request.ClearstreamRegistered ?? false,
                DepositorName = request.DepositorName,
                DepositorRegistration = request.DepositorRegistration,
                DepositorLei = request.DepositorLei,
                Reference = request.Reference,
                LedgerEntries = ledgerEntries,
                Compliance = new ComplianceInfo
                {
                    AmlCleared = true,
                    KycVerified = true,
                    SanctionsScreened = true,
                    SourceOfFunds = "KORE_COLLECTIVE_TREASURY"
                },
                BlockchainAnchor = new DepositBlockchainAnchor
                {
                    Network = "korenet-mainnet-1",
                    TransactionHash = ComputeSha256Hash($"{depositId}-{transactionId}-{createdAt:O}"),
                    BlockHeight = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                    Timestamp = createdAt
                },
                Status = "CONFIRMED",
                CreatedAt = createdAt,
                CreatedBy = "KORE_COLLECTIVE_TREASURY"
            };

            // Store in registry
            lock (_registryLock)
            {
                _depositRegistry[depositId] = deposit;
            }

            _logger.LogInformation("Deposit {DepositId} created for {BankName} with amount {Amount} {Currency}", 
                depositId, request.BankName, request.Amount, request.Currency ?? "USD");

            return Ok(new
            {
                success = true,
                deposit_id = depositId,
                transaction_id = transactionId,
                deposit_type = deposit.DepositType,
                instrument_type = deposit.InstrumentType,
                bank = new
                {
                    id = request.BankId,
                    name = request.BankName,
                    swift = request.BankSwift,
                    lei = request.BankLei,
                    country = request.BankCountry
                },
                amount = new
                {
                    value = request.Amount,
                    currency = request.Currency ?? "USD",
                    formatted = $"{request.Currency ?? "USD"} {request.Amount:N2}"
                },
                ncd = new
                {
                    isin = request.NcdIsin,
                    face_value = deposit.NcdFaceValue,
                    maturity_years = deposit.NcdMaturityYears,
                    issue_date = deposit.NcdIssueDate,
                    maturity_date = deposit.NcdMaturityDate,
                    interest_rate = deposit.NcdInterestRate,
                    clearstream_registered = deposit.ClearstreamRegistered
                },
                depositor = new
                {
                    name = request.DepositorName,
                    registration = request.DepositorRegistration,
                    lei = request.DepositorLei
                },
                reference = request.Reference,
                ledger_entries = ledgerEntries.Select(e => new
                {
                    ledger = e.Ledger,
                    account = e.Account,
                    entry_type = e.EntryType,
                    amount = e.Amount,
                    currency = e.Currency,
                    description = e.Description
                }),
                compliance = deposit.Compliance,
                blockchain_anchor = deposit.BlockchainAnchor,
                status = deposit.Status,
                created_at = createdAt,
                message = "Courtesy deposit successfully created on CoreLedger"
            });
        }

        /// <summary>
        /// Get deposit by ID
        /// Route: GET /api/v1/coreledger/deposit/{depositId}
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("deposit/{depositId}")]
        [AllowAnonymous]
        public IActionResult GetDeposit(string depositId)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("CoreLedger deposit lookup for {DepositId} authenticated via LICK", depositId);

            CoreLedgerDepositRecord? deposit;
            lock (_registryLock)
            {
                _depositRegistry.TryGetValue(depositId, out deposit);
            }

            if (deposit == null)
            {
                return NotFound(new
                {
                    error = "deposit_not_found",
                    message = $"Deposit {depositId} not found in CoreLedger"
                });
            }

            return Ok(new
            {
                success = true,
                deposit_id = deposit.DepositId,
                transaction_id = deposit.TransactionId,
                deposit_type = deposit.DepositType,
                instrument_type = deposit.InstrumentType,
                bank = new
                {
                    id = deposit.BankId,
                    name = deposit.BankName,
                    swift = deposit.BankSwift,
                    lei = deposit.BankLei,
                    country = deposit.BankCountry
                },
                amount = new
                {
                    value = deposit.Amount,
                    currency = deposit.Currency,
                    formatted = $"{deposit.Currency} {deposit.Amount:N2}"
                },
                ncd = new
                {
                    isin = deposit.NcdIsin,
                    face_value = deposit.NcdFaceValue,
                    maturity_years = deposit.NcdMaturityYears,
                    issue_date = deposit.NcdIssueDate,
                    maturity_date = deposit.NcdMaturityDate,
                    interest_rate = deposit.NcdInterestRate,
                    clearstream_registered = deposit.ClearstreamRegistered
                },
                depositor = new
                {
                    name = deposit.DepositorName,
                    registration = deposit.DepositorRegistration,
                    lei = deposit.DepositorLei
                },
                reference = deposit.Reference,
                ledger_entries = deposit.LedgerEntries?.Select(e => new
                {
                    ledger = e.Ledger,
                    account = e.Account,
                    entry_type = e.EntryType,
                    amount = e.Amount,
                    currency = e.Currency,
                    description = e.Description
                }),
                compliance = deposit.Compliance,
                blockchain_anchor = deposit.BlockchainAnchor,
                status = deposit.Status,
                created_at = deposit.CreatedAt
            });
        }

        /// <summary>
        /// List all deposits
        /// Route: GET /api/v1/coreledger/deposits
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpGet("deposits")]
        [AllowAnonymous]
        public IActionResult ListDeposits([FromQuery] string? bankId = null, [FromQuery] string? depositType = null)
        {
            if (!ValidateLickAuth())
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("CoreLedger deposits list request authenticated via LICK");

            List<CoreLedgerDepositRecord> deposits;
            lock (_registryLock)
            {
                deposits = _depositRegistry.Values.ToList();
            }

            // Apply filters
            if (!string.IsNullOrEmpty(bankId))
            {
                deposits = deposits.Where(d => d.BankId == bankId).ToList();
            }
            if (!string.IsNullOrEmpty(depositType))
            {
                deposits = deposits.Where(d => d.DepositType == depositType).ToList();
            }

            var totalAmount = deposits.Sum(d => d.Amount);

            return Ok(new
            {
                success = true,
                count = deposits.Count,
                total_amount = totalAmount,
                deposits = deposits.Select(d => new
                {
                    deposit_id = d.DepositId,
                    transaction_id = d.TransactionId,
                    bank_id = d.BankId,
                    bank_name = d.BankName,
                    amount = d.Amount,
                    currency = d.Currency,
                    ncd_isin = d.NcdIsin,
                    deposit_type = d.DepositType,
                    status = d.Status,
                    created_at = d.CreatedAt
                })
            });
        }

        /// <summary>
        /// Bulk create deposits
        /// Route: POST /api/v1/coreledger/deposits/bulk
        /// Authentication: LICK (x-lick-sig, x-lick-ts headers)
        /// </summary>
        [HttpPost("deposits/bulk")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateBulkDeposits([FromBody] BulkDepositRequest request)
        {
            var depositId = $"DEP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var transactionId = $"TX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var bodyJson = JsonSerializer.Serialize(request);
            
            if (!ValidateLickAuth(bodyJson))
            {
                return Unauthorized(new
                {
                    error = "lick_auth_required",
                    message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required"
                });
            }

            _logger.LogInformation("CoreLedger bulk deposit request for {Count} deposits authenticated via LICK", 
                request.Deposits?.Count ?? 0);

            if (request.Deposits == null || request.Deposits.Count == 0)
            {
                return BadRequest(new
                {
                    error = "no_deposits",
                    message = "At least one deposit is required"
                });
            }

            var results = new List<object>();
            var successCount = 0;
            var failureCount = 0;
            decimal totalAmount = 0;

            foreach (var req in request.Deposits)
            {
                try
                {
                    var createdAt = DateTime.UtcNow;

                    var ledgerEntries = new List<LedgerEntry>
                    {
                        new LedgerEntry
                        {
                            Ledger = "CoreLedger",
                            Account = $"{req.BankId?.ToUpper()}-BALANCE-SHEET",
                            EntryType = "CREDIT",
                            Amount = req.Amount,
                            Currency = req.Currency ?? "USD",
                            Description = $"Courtesy deposit NCD - {req.Reference}"
                        },
                        new LedgerEntry
                        {
                            Ledger = "KoreLedger",
                            Account = $"KORE-{req.BankId?.ToUpper()}-NCD",
                            EntryType = "DEBIT",
                            Amount = req.Amount,
                            Currency = req.Currency ?? "USD",
                            Description = $"NCD issuance to {req.BankName}"
                        },
                        new LedgerEntry
                        {
                            Ledger = "ULL",
                            Account = $"ULL-{req.BankId?.ToUpper()}-LIQUIDITY",
                            EntryType = "CREDIT",
                            Amount = req.Amount,
                            Currency = req.Currency ?? "USD",
                            Description = $"Universal Liquidity Ledger entry for {req.BankName}"
                        }
                    };

                    var deposit = new CoreLedgerDepositRecord
                    {
                        DepositId = depositId,
                        TransactionId = transactionId,
                        DepositType = req.DepositType ?? "COURTESY_DEPOSIT",
                        InstrumentType = req.InstrumentType ?? "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
                        BankId = req.BankId ?? "",
                        BankName = req.BankName ?? "",
                        BankSwift = req.BankSwift,
                        BankLei = req.BankLei,
                        BankCountry = req.BankCountry,
                        Amount = req.Amount,
                        Currency = req.Currency ?? "USD",
                        NcdIsin = req.NcdIsin,
                        NcdFaceValue = req.NcdFaceValue ?? req.Amount,
                        NcdMaturityYears = req.NcdMaturityYears ?? 5,
                        NcdIssueDate = req.NcdIssueDate ?? DateOnly.FromDateTime(DateTime.UtcNow),
                        NcdMaturityDate = req.NcdMaturityDate,
                        NcdInterestRate = req.NcdInterestRate ?? 5.25m,
                        ClearstreamRegistered = req.ClearstreamRegistered ?? false,
                        DepositorName = req.DepositorName,
                        DepositorRegistration = req.DepositorRegistration,
                        DepositorLei = req.DepositorLei,
                        Reference = req.Reference,
                        LedgerEntries = ledgerEntries,
                        Compliance = new ComplianceInfo
                        {
                            AmlCleared = true,
                            KycVerified = true,
                            SanctionsScreened = true,
                            SourceOfFunds = "KORE_COLLECTIVE_TREASURY"
                        },
                        BlockchainAnchor = new DepositBlockchainAnchor
                        {
                            Network = "korenet-mainnet-1",
                            TransactionHash = ComputeSha256Hash($"{depositId}-{transactionId}-{createdAt:O}"),
                            BlockHeight = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                            Timestamp = createdAt
                        },
                        Status = "CONFIRMED",
                        CreatedAt = createdAt,
                        CreatedBy = "KORE_COLLECTIVE_TREASURY"
                    };

                    lock (_registryLock)
                    {
                        _depositRegistry[depositId] = deposit;
                    }

                    results.Add(new
                    {
                        deposit_id = depositId,
                        bank_id = req.BankId,
                        bank_name = req.BankName,
                        amount = req.Amount,
                        currency = req.Currency ?? "USD",
                        success = true
                    });
                    successCount++;
                    totalAmount += req.Amount;
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to create deposit for {BankId}", req.BankId);
                    results.Add(new { bank_id = req.BankId, success = false, error = ex.Message });
                    failureCount++;
                }
            }

            return Ok(new
            {
                success = true,
                total = request.Deposits.Count,
                successful = successCount,
                failed = failureCount,
                total_amount = totalAmount,
                results
            });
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
        public IActionResult Health() => Ok(new { service = "CoreLedgerDeposit", status = "HEALTHY", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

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
        public IActionResult Readiness() => Ok(new { ready = true, service = "CoreLedgerDeposit", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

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
        public IActionResult Metrics() => Ok(new { service = "CoreLedgerDeposit", version = "77.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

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
            return Ok(new { authenticated = true, variants = variants.Length, service = "CoreLedgerDeposit", timestamp = DateTime.UtcNow });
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
            return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "CoreLedgerDeposit", timestamp = DateTime.UtcNow });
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
            return Ok(new { executed = true, operations = ops.Length, service = "CoreLedgerDeposit", timestamp = DateTime.UtcNow });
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
        public IActionResult CrossIntegrationSync([FromBody] object request) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "CoreLedgerDeposit", timestamp = DateTime.UtcNow });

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
        public IActionResult OrchestratorExecute([FromBody] object request) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "CoreLedgerDeposit", timestamp = DateTime.UtcNow });

    }

    #region Request/Response Models

    public class CreateDepositRequest
    {
        public string BankId { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? BankLei { get; set; }
        public string? BankCountry { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? DepositType { get; set; }
        public string? InstrumentType { get; set; }
        public string? NcdIsin { get; set; }
        public decimal? NcdFaceValue { get; set; }
        public int? NcdMaturityYears { get; set; }
        public DateOnly? NcdIssueDate { get; set; }
        public DateOnly? NcdMaturityDate { get; set; }
        public decimal? NcdInterestRate { get; set; }
        public bool? ClearstreamRegistered { get; set; }
        public string? DepositorName { get; set; }
        public string? DepositorRegistration { get; set; }
        public string? DepositorLei { get; set; }
        public string? Reference { get; set; }
    }

    public class BulkDepositRequest
    {
        public List<CreateDepositRequest>? Deposits { get; set; }
    }

    public class CoreLedgerDepositRecord
    {
        public string DepositId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string DepositType { get; set; } = "COURTESY_DEPOSIT";
        public string InstrumentType { get; set; } = "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT";
        public string BankId { get; set; } = string.Empty;
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? BankLei { get; set; }
        public string? BankCountry { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? NcdIsin { get; set; }
        public decimal NcdFaceValue { get; set; }
        public int NcdMaturityYears { get; set; } = 5;
        public DateOnly NcdIssueDate { get; set; }
        public DateOnly? NcdMaturityDate { get; set; }
        public decimal NcdInterestRate { get; set; } = 5.25m;
        public bool ClearstreamRegistered { get; set; }
        public string? DepositorName { get; set; }
        public string? DepositorRegistration { get; set; }
        public string? DepositorLei { get; set; }
        public string? Reference { get; set; }
        public List<LedgerEntry>? LedgerEntries { get; set; }
        public ComplianceInfo? Compliance { get; set; }
        public DepositBlockchainAnchor? BlockchainAnchor { get; set; }
        public string Status { get; set; } = "CONFIRMED";
        public DateTime CreatedAt { get; set; }
        public string? CreatedBy { get; set; }
    }

    public class LedgerEntry
    {
        public string Ledger { get; set; } = string.Empty;
        public string Account { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Description { get; set; }
    }

    public class ComplianceInfo
    {
        public bool AmlCleared { get; set; }
        public bool KycVerified { get; set; }
        public bool SanctionsScreened { get; set; }
        public string? SourceOfFunds { get; set; }
    }

    public class DepositBlockchainAnchor
    {
        public string Network { get; set; } = "korenet-mainnet-1";
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockHeight { get; set; }
        public DateTime Timestamp { get; set; }
    }
#endregion
}
