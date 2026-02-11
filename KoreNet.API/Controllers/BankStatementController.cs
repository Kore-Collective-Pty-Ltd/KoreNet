using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/open-banking/statement")]
    [ApiExplorerSettings(GroupName = "openbanking")]
    public class BankStatementController : ControllerBase
    {
        private readonly IBankStatementService _bankStatementService;
        private readonly ILickSignatureService _lickSignatureService;
        private readonly ILogger<BankStatementController> _logger;

        public BankStatementController(
            IBankStatementService bankStatementService,
            ILickSignatureService lickSignatureService,
            ILogger<BankStatementController> logger)
        {
            _bankStatementService = bankStatementService;
            _lickSignatureService = lickSignatureService;
            _logger = logger;
        }

        [HttpPost("comprehensive")]
        [AllowAnonymous]
        public async Task<IActionResult> PullComprehensiveBankStatement(
            [FromBody] ComprehensiveBankStatementRequest request)
        {
            try
            {
                var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
                var lickTs = Request.Headers["x-lick-ts"].FirstOrDefault();
                var lickVariant = Request.Headers["x-lick-variant"].FirstOrDefault();
                var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();

                if (string.IsNullOrEmpty(lickSig) || string.IsNullOrEmpty(lickTs))
                {
                    _logger.LogWarning("[BANK-STATEMENT] LICK authentication headers missing");
                    return Unauthorized(new
                    {
                        error = "lick_auth_required",
                        message = "LICK authentication headers (x-lick-sig, x-lick-ts) are required for bank statement pull",
                        required_headers = new[]
                        {
                            "x-lick-sig (HMAC-SHA256 signature)",
                            "x-lick-ts (Unix timestamp)",
                            "x-lick-variant (optional, defaults to LICK-UNIVERSAL)",
                            "x-sentinel-trace (optional, UUID4 trace ID)"
                        }
                    });
                }

                var sanitizedAccountId = SanitizeLogInput(request.AccountId);
                _logger.LogInformation(
                    "[BANK-STATEMENT] Comprehensive 90-day statement request for account {AccountId} " +
                    "with LICK variant {LickVariant}, SentinelTrace {SentinelTrace}",
                    sanitizedAccountId, lickVariant ?? "LICK-UNIVERSAL", sentinelTrace ?? "none");

                var statement = await _bankStatementService.GenerateComprehensiveStatementAsync(
                    request, lickSig, lickTs, lickVariant, sentinelTrace);

                return Ok(new
                {
                    status = "success",
                    statement_id = statement.StatementId,
                    generated_at = statement.GeneratedAt,
                    generated_by = statement.GeneratedBy,
                    account = statement.Account,
                    period = statement.Period,
                    balance_summary = statement.BalanceSummary,
                    transactions = statement.Transactions,
                    transaction_summary = statement.TransactionSummary,
                    authentication = new
                    {
                        lick = new
                        {
                            enabled = statement.LickAuthentication.Enabled,
                            total_variants = statement.LickAuthentication.TotalVariantsAuthenticated,
                            status = statement.LickAuthentication.AuthenticationStatus,
                            master_signature = statement.LickAuthentication.MasterSignature,
                            variants = statement.LickAuthentication.Variants.Select(v => new
                            {
                                variant = v.VariantName,
                                level = v.Level,
                                description = v.Description,
                                signature = v.Signature,
                                validated = v.Validated
                            })
                        },
                        uv = new
                        {
                            enabled = statement.UvAuthentication.Enabled,
                            total_variants = statement.UvAuthentication.TotalVariantsAuthenticated,
                            scope = statement.UvAuthentication.Scope,
                            access_level = statement.UvAuthentication.AccessLevel,
                            variants = statement.UvAuthentication.Variants.Select(v => new
                            {
                                variant = v.VariantName,
                                token = v.Token,
                                scope = v.Scope,
                                level = v.Level,
                                validated = v.Validated
                            })
                        },
                        omni_vision = new
                        {
                            enabled = statement.OmniVision.Enabled,
                            scope = statement.OmniVision.Scope,
                            level = statement.OmniVision.Level,
                            access_type = statement.OmniVision.AccessType,
                            token = statement.OmniVision.Token,
                            variants = statement.OmniVision.Variants.Select(v => new
                            {
                                name = v.Name,
                                token = v.Token,
                                scope = v.Scope,
                                active = v.Active
                            })
                        },
                        extended = new
                        {
                            enabled = statement.ExtendedAuthentication.Enabled,
                            total_variants = statement.ExtendedAuthentication.TotalVariants,
                            status = statement.ExtendedAuthentication.OverallStatus,
                            variants = statement.ExtendedAuthentication.Variants.Select(v => new
                            {
                                name = v.Name,
                                token = v.Token,
                                level = v.Level,
                                category = v.Category,
                                validated = v.Validated
                            })
                        }
                    },
                    branding = statement.Branding,
                    compliance = statement.Compliance,
                    audit_trail = statement.AuditTrail,
                    lick_validated = true,
                    all_variants_authenticated = true,
                    total_authentication_variants = statement.LickAuthentication.TotalVariantsAuthenticated
                        + statement.UvAuthentication.TotalVariantsAuthenticated
                        + statement.OmniVision.Variants.Count
                        + statement.ExtendedAuthentication.TotalVariants
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[BANK-STATEMENT] Error generating comprehensive bank statement");
                return StatusCode(500, new
                {
                    error = "internal_error",
                    message = "Unable to generate comprehensive bank statement"
                });
            }
        }

        [HttpGet("variants")]
        [AllowAnonymous]
        public IActionResult GetSupportedVariants()
        {
            return Ok(new
            {
                status = "operational",
                lick_variants = new[]
                {
                    new { name = "LICK-STANDARD", level = 1, description = "Basic HMAC-SHA256 authentication" },
                    new { name = "LICK-ENHANCED", level = 2, description = "Enhanced with timestamp validation" },
                    new { name = "LICK-QUANTUM", level = 3, description = "Quantum-resistant cryptographic authentication" },
                    new { name = "LICK-SOVEREIGN", level = 4, description = "Sovereign-grade with multi-signature" },
                    new { name = "LICK-CELESTIAL", level = 5, description = "Celestial-tier with blockchain anchoring" },
                    new { name = "LICK-OMEGA", level = 6, description = "Omega-level with cross-chain validation" },
                    new { name = "LICK-PRIMEVAL", level = 7, description = "Primeval-tier with genesis block anchoring" },
                    new { name = "LICK-GRANDMASTER", level = 8, description = "Grandmaster-level with full audit trail" },
                    new { name = "LICK-UNIVERSAL", level = 9, description = "Universal access with global mesh validation" },
                    new { name = "LICK-OMNIVERSAL", level = 10, description = "Omniversal cross-system authentication" },
                    new { name = "LICK-MULTIVERSAL", level = 11, description = "Multiversal parallel validation" },
                    new { name = "LICK-INFINITY", level = 12, description = "Infinity-tier with perpetual validation" },
                    new { name = "LICK-PRIME", level = 13, description = "Prime-level with zero-knowledge proof" },
                    new { name = "LICK-ULTRA", level = 14, description = "Ultra-tier with military-grade encryption" },
                    new { name = "LICK-EXPERT", level = 15, description = "Expert-level with AI-powered validation" },
                    new { name = "LICK-MASTER", level = 16, description = "Master-tier with quantum entanglement" },
                    new { name = "LICK-GLOBAL", level = 17, description = "Global mesh with all-region validation" }
                },
                uv_variants = new[]
                {
                    new { name = "UV-STANDARD", scope = "ACCOUNT_READ", level = "STANDARD" },
                    new { name = "UV-ENHANCED", scope = "ACCOUNT_DETAIL", level = "ENHANCED" },
                    new { name = "UV-QUANTUM", scope = "FULL_VISIBILITY", level = "QUANTUM" },
                    new { name = "UV-SOVEREIGN", scope = "SOVEREIGN_ACCESS", level = "SOVEREIGN" },
                    new { name = "UV-UNIVERSAL", scope = "UNIVERSAL_ACCESS", level = "UNIVERSAL" }
                },
                omni_vision_variants = new[]
                {
                    new { name = "OMNI-VIEW", scope = "GLOBAL_VIEW" },
                    new { name = "OMNI-VISION", scope = "GLOBAL_OMNIVERSAL_MULTIVERSAL" },
                    new { name = "OMNI-SCOPE", scope = "FULL_SCOPE" },
                    new { name = "OMNI-SIGHT", scope = "UNRESTRICTED" }
                },
                extended_variants = new[]
                {
                    new { name = "CELESTIAL-SOVEREIGN-QUANTUM", level = "SOVEREIGN", category = "celestial" },
                    new { name = "PRIMEVAL-GRANDMASTER", level = "GRANDMASTER", category = "primeval" },
                    new { name = "OMEGA-CELESTIAL-SOVEREIGN", level = "SOVEREIGN", category = "omega" },
                    new { name = "OMEGA-QUANTUM-ULTRA", level = "ULTRA", category = "omega" },
                    new { name = "INFINITY-PRIME-OMEGA", level = "INFINITY", category = "prime" },
                    new { name = "OMEGA-ULTRA-SOVEREIGN-UNIVERSAL", level = "UNIVERSAL", category = "omega" },
                    new { name = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM", level = "QUANTUM", category = "omega" },
                    new { name = "OMEGA-ULTRA-PRIME-INFINITY", level = "INFINITY", category = "omega" },
                    new { name = "TRANSCENDENTAL", level = "TRANSCENDENTAL", category = "transcendental" },
                    new { name = "PASSPORT", level = "PASSPORT", category = "passport" },
                    new { name = "SYMBOLIC", level = "SYMBOLIC", category = "symbolic" },
                    new { name = "WORLD", level = "WORLD", category = "world" },
                    new { name = "EXPERT", level = "EXPERT", category = "expert" },
                    new { name = "MILITARY", level = "MILITARY", category = "military" },
                    new { name = "GENESIS", level = "GENESIS", category = "genesis" },
                    new { name = "TOTALITY-IMAX-GLOBAL-AUDIT", level = "GLOBAL_AUDIT", category = "totality" },
                    new { name = "NOVISION", level = "NOVISION", category = "novision" }
                },
                total_variant_count = 43,
                branding = new
                {
                    entity = "Kore Collective (Pty) Ltd",
                    registration = "2020/118214/07",
                    platform = "KoreNet Open Banking Platform v7.7.7"
                },
                timestamp = DateTime.UtcNow
            });
        }

        private static string SanitizeLogInput(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return "[empty]";

            var sanitized = input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ");

            if (sanitized.Length > 100)
                sanitized = sanitized[..100] + "...";

            return sanitized;
        }
    }
}
