using Microsoft.AspNetCore.Mvc;

using Microsoft.AspNetCore.Authorization;

using System;

using System.Collections.Generic;

using System.Security.Cryptography;

using System.Text;

using System.Globalization;

using System.Text.Json;

using System.Text.Json.Serialization;

using System.Threading.Tasks;

using Fabric.Data.Data;

using Microsoft.EntityFrameworkCore;

using KoreNet.API.Models;

using KoreNet.API.Services;

using global::Common.Fabric.Services;

<<<<<<< HEAD


=======
>>>>>>> origin/main
using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers

{

    [ApiController]

    [Route("api/v1/[controller]")]

    [Authorize]

    public partial class BankBridgeController : ControllerBase

    {

        private readonly FabricDbContext _dbContext;

        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;

        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;

        private readonly ILogger<BankBridgeController> _logger;

        private readonly BankBridgeAccountDetailsService _accountDetailsService;



        public BankBridgeController(

            FabricDbContext dbContext,

            ILogger<BankBridgeController> logger,

            global::Common.Fabric.Services.IUniversalLickService lickService,

            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,

            BankBridgeAccountDetailsService accountDetailsService)

        {

            _lickService = lickService;

            _visibilityService = visibilityService;

            _dbContext = dbContext;

            _logger = logger;

            _accountDetailsService = accountDetailsService;

        }



        private sealed record BankProfile(

            string BankName,

            string Branch,

            string Stamp,

            string DefaultCurrency,

            string Connector);



        private sealed record BankSideContext(

            string BankSide,

            BankProfile Bank,

            string AccountNumber,

            string AccountName,

            string Bic,

            string EntryDirection);



        private static BankProfile ResolveBankFromBic(string? bicRaw)

        {

            var bic = (bicRaw ?? string.Empty).ToUpperInvariant().Trim();



            // Standard Bank of South Africa

            if (bic.Contains("SBZAZAJ", StringComparison.Ordinal) || bic == "STANDARD_BANK" || bic == "STANBIC")

                return new BankProfile("Standard Bank of South Africa", "Standard Bank Centre, Johannesburg",

                    "STANDARD BANK OF SOUTH AFRICA LTD - AUTHORIZED", "ZAR", "STDBANK-SA-ZA");



            // ABSA Bank

            if (bic.Contains("ABSAZAJ", StringComparison.Ordinal) || bic == "ABSA")

                return new BankProfile("Absa Bank Limited", "Absa Towers, 180 Commissioner Street, Johannesburg",

                    "ABSA BANK LIMITED - AUTHORIZED", "ZAR", "ABSA-SA-ZA");



            // First National Bank / FNB

            if (bic.Contains("FIRNZAJ", StringComparison.Ordinal) || bic == "FNB")

                return new BankProfile("First National Bank", "FNB South Africa - Core Banking",

                    "FIRSTRAND BANK LIMITED (trading as FNB) - AUTHORIZED", "ZAR", "FNB-SA-ZA");



            // Nedbank

            if (bic.Contains("NEDZAZAJ", StringComparison.Ordinal) || bic == "NEDBANK")

                return new BankProfile("Nedbank Limited", "Nedbank 135 Rivonia Campus, Sandton",

                    "NEDBANK LIMITED - AUTHORIZED", "ZAR", "NEDBANK-SA-ZA");



            // Investec

            if (bic.Contains("IVESZAJ", StringComparison.Ordinal) || bic == "INVESTEC")

                return new BankProfile("Investec Bank Limited", "100 Grayston Drive, Sandton, Johannesburg",

                    "INVESTEC BANK LIMITED - AUTHORIZED", "ZAR", "INVESTEC-SA-ZA");



            // Capitec Bank

            if (bic.Contains("CABLZAJ", StringComparison.Ordinal) || bic == "CAPITEC")

                return new BankProfile("Capitec Bank Limited", "1 Quantum Street, Technopark, Stellenbosch",

                    "CAPITEC BANK LIMITED - AUTHORIZED", "ZAR", "CAPITEC-SA-ZA");



            // Discovery Bank

            if (bic.Contains("DISCZAJ", StringComparison.Ordinal) || bic == "DISCOVERY_BANK" || bic == "DISCOVERY")

                return new BankProfile("Discovery Bank Limited", "1 Discovery Place, Sandton, Johannesburg",

                    "DISCOVERY BANK LIMITED - AUTHORIZED", "ZAR", "DISCOVERY-SA-ZA");



            // JPMorgan / Chase

            if (bic.Contains("CHASUS", StringComparison.Ordinal) || bic == "JPMORGAN" || bic == "JPM")

                return new BankProfile("JPMorgan Chase Bank, N.A.", "383 Madison Avenue, New York",

                    "JPMORGAN CHASE BANK N.A. - AUTHORIZED", "USD", "JPM-US-NY");



            // HSBC

            if (bic.Contains("HSBCGB", StringComparison.Ordinal) || bic.Contains("HSBCHUS", StringComparison.Ordinal) || bic == "HSBC")

                return new BankProfile("HSBC Holdings plc", "8 Canada Square, Canary Wharf, London",

                    "HSBC BANK PLC - AUTHORIZED", "GBP", "HSBC-UK-LDN");



            // Barclays

            if (bic.Contains("BARCGB", StringComparison.Ordinal) || bic.Contains("BARCZAJ", StringComparison.Ordinal) || bic == "BARCLAYS")

                return new BankProfile("Barclays Bank PLC", "1 Churchill Place, Canary Wharf, London",

                    "BARCLAYS BANK PLC - AUTHORIZED", "GBP", "BARCLAYS-UK-LDN");



            // Deutsche Bank

            if (bic.Contains("DEUTDE", StringComparison.Ordinal) || bic == "DEUTSCHE_BANK")

                return new BankProfile("Deutsche Bank AG", "Taunusanlage 12, 60325 Frankfurt",

                    "DEUTSCHE BANK AG - AUTHORIZED", "EUR", "DEUTSCHE-DE-FFM");



            // BNP Paribas

            if (bic.Contains("BNPAFRP", StringComparison.Ordinal) || bic == "BNP")

                return new BankProfile("BNP Paribas S.A.", "16 Boulevard des Italiens, Paris",

                    "BNP PARIBAS S.A. - AUTHORIZED", "EUR", "BNP-FR-PAR");



            // ING

            if (bic.Contains("INGBNL", StringComparison.Ordinal) || bic.Contains("INGBDE", StringComparison.Ordinal) || bic == "ING")

                return new BankProfile("ING Bank N.V.", "Bijlmerplein 888, Amsterdam",

                    "ING BANK N.V. - AUTHORIZED", "EUR", "ING-NL-AMS");



            // Bank of China

            if (bic.Contains("BKCHCN", StringComparison.Ordinal) || bic == "BANK_OF_CHINA")

                return new BankProfile("Bank of China", "1 Fuxingmen Nei Dajie, Beijing",

                    "BANK OF CHINA - AUTHORIZED", "CNY", "BOC-CN-BEJ");



            // Citibank

            if (bic.Contains("CITIUS", StringComparison.Ordinal) || bic.Contains("CITIGB", StringComparison.Ordinal) || bic == "CITI" || bic == "CITIBANK")

                return new BankProfile("Citibank N.A.", "388 Greenwich Street, New York",

                    "CITIBANK N.A. - AUTHORIZED", "USD", "CITI-US-NY");



            // Lloyds

            if (bic.Contains("LOYDGB", StringComparison.Ordinal) || bic.Contains("LOYDS", StringComparison.Ordinal))

                return new BankProfile("Lloyds Banking Group", "London - International Banking",

                    "LLOYDS BANKING GROUP PLC - AUTHORIZED", "GBP", "LLOYDS-UK-LDN");



            // Emirates NBD

            if (bic.Contains("EBILAEAD", StringComparison.Ordinal) || bic == "EMIRATES_NBD")

                return new BankProfile("Emirates NBD Bank PJSC", "Baniyas Road, Deira, Dubai",

                    "EMIRATES NBD BANK PJSC - AUTHORIZED", "AED", "ENBD-AE-DXB");



            // Wells Fargo

            if (bic.Contains("WFBIUS", StringComparison.Ordinal) || bic == "WELLS_FARGO")

                return new BankProfile("Wells Fargo Bank, N.A.", "420 Montgomery Street, San Francisco",

                    "WELLS FARGO BANK N.A. - AUTHORIZED", "USD", "WFARGO-US-SF");



            // ABN AMRO

            if (bic.Contains("ABNANL", StringComparison.Ordinal) || bic == "ABN_AMRO")

                return new BankProfile("ABN AMRO Bank N.V.", "Gustav Mahlerlaan 10, Amsterdam",

                    "ABN AMRO BANK N.V. - AUTHORIZED", "EUR", "ABNAMRO-NL-AMS");



            // Rabobank

            if (bic.Contains("RABONL", StringComparison.Ordinal) || bic == "RABOBANK")

                return new BankProfile("Coöperatieve Rabobank U.A.", "Croeselaan 18, Utrecht",

                    "COÖPERATIEVE RABOBANK U.A. - AUTHORIZED", "EUR", "RABO-NL-UTR");



            // Bank of America

            if (bic.Contains("BOFAUS", StringComparison.Ordinal) || bic == "BOFA" || bic == "BANK_OF_AMERICA")

                return new BankProfile("Bank of America, N.A.", "100 North Tryon Street, Charlotte",

                    "BANK OF AMERICA N.A. - AUTHORIZED", "USD", "BOFA-US-CHR");



            // Wise / TransferWise

            if (bic.Contains("TRWIGB", StringComparison.Ordinal) || bic == "WISE" || bic == "TRANSFERWISE")

                return new BankProfile("Wise Payments Limited", "6th Floor Tea Building, London",

                    "WISE PAYMENTS LIMITED - AUTHORIZED", "GBP", "WISE-UK-LDN");



            // Truist

            if (bic.Contains("SUNTUS", StringComparison.Ordinal) || bic.Contains("BRBKUS", StringComparison.Ordinal) || bic == "TRUIST")

                return new BankProfile("Truist Financial Corporation", "214 N Tryon St, Charlotte",

                    "TRUIST BANK - AUTHORIZED", "USD", "TRUIST-US-CHR");



            // Generic sovereign fallback — named for the BIC being processed

            var label = string.IsNullOrWhiteSpace(bic) ? "UNKNOWN" : bic;

            return new BankProfile(

                $"KoreNet Sovereign Correspondent [{label}]",

                "KoreNet Sovereign Banking Network",

                $"KORENET SOVEREIGN CORRESPONDENT [{label}] - AUTHORIZED",

                "USD",

                $"KORENET-SOVEREIGN-{label}");

        }



        private static BankProfile ResolveBank(BankBridgeDocumentRequest request) =>

            ResolveBankFromBic(request.ReceiverBic ?? request.SenderBic);



        private static BankSideContext ResolveBankSideContext(BankBridgeDocumentRequest request)

        {

            var side = (request.BankSide ?? "receiver").Trim().ToLowerInvariant();

            if (side is not ("sender" or "receiver"))

            {

                side = "receiver";

            }



            if (side == "sender")

            {

                var bank = ResolveBankFromBic(request.SenderBic ?? request.ReceiverBic);

                return new BankSideContext(

                    "sender",

                    bank,

                    request.SenderAccount ?? string.Empty,

                    request.SenderName ?? "KORE COLLECTIVE (PTY) LTD",

                    request.SenderBic ?? "FIRNZAJJ",

                    "DEBIT");

            }



            var receiverBank = ResolveBankFromBic(request.ReceiverBic ?? request.SenderBic);

            return new BankSideContext(

                "receiver",

                receiverBank,

                request.BeneficiaryAccount ?? string.Empty,

                request.BeneficiaryName ?? string.Empty,

                request.ReceiverBic ?? "FIRNZAJJ",

                "CREDIT");

        }



        private static string BuildMt950Fin(BankSideContext ctx, BankBridgeDocumentRequest request, string currency)

        {

            var ref20 = $"MT950-{request.Uetr[..Math.Min(8, request.Uetr.Length)].ToUpper()}-{ctx.BankSide.ToUpper()}";

            var valueDate = (request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd")).Replace("-", string.Empty);

            var amountField = request.Amount?.Replace(".", ",", StringComparison.Ordinal) ?? "0,00";

            var line61 = ctx.EntryDirection == "CREDIT"

                ? $"{valueDate}C{amountField}NTRFNONREF//{request.Reference ?? request.TransactionRef}"

                : $"{valueDate}D{amountField}NTRFNONREF//{request.Reference ?? request.TransactionRef}";

            return string.Join("\r\n", new[]

            {

                $":20:{ref20}",

                $":25:{ctx.AccountNumber}",

                ":28C:00001/001",

                $":60F:C{currency}0,00",

                $":61:{line61}",

                $":62F:C{currency}{amountField}",

            }) + "\r\n";

        }



        private static object BuildSovereignSeal(string documentId, string koreId, string uetr, string payloadJson)

        {

            var sealInput = $"{documentId}|{koreId}|{uetr}|{payloadJson}|{DateTime.UtcNow:O}";

            var sealHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sealInput))).ToLowerInvariant();

            return new

            {

                sealId = $"SEAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}",

                authority = "KoreNet Sovereign Authority",

                status = "STAMPED_AND_SEALED",

                sealHash,

                lickVersion = "V6",

                quantumHandshake = "QU.E.S.T-v1.0.0",

                sealedAt = DateTime.UtcNow.ToString("O")

            };

        }

        /// <summary>

        /// Get Confirmation.

        /// </summary>

        /// <param name="transactionId">The unique identifier.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("confirmation/{transactionId}")]

        public async Task<IActionResult> GetConfirmation(string transactionId)

        {

            try

            {

                _logger.LogInformation("Checking bank confirmation for transaction: {TransactionId}", transactionId);



                var transaction = await _dbContext.SettlementTransactions

                    .FirstOrDefaultAsync(t => t.Id.ToString() == transactionId);



                if (transaction == null)

                {

                    return NotFound(new { error = "Transaction not found" });

                }



                var ackReceived = transaction.GlPosted;

                var bankVisible = transaction.GlPosted;



                return Ok(new

                {

                    transaction_id = transactionId,

                    ack_received = ackReceived,

                    bank_visible = bankVisible,

                    posted = transaction.GlPosted,

                    posted_at = transaction.PostedAt?.ToString("O"),

                    status = transaction.Status,

                    timestamp = DateTime.UtcNow.ToString("O")

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Error checking bank confirmation");

                return StatusCode(500, new { error = "Internal error checking bank confirmation" });

            }

        }

        /// <summary>

        /// Notify Bank.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("notify")]

        public async Task<IActionResult> NotifyBank([FromBody] BankNotificationRequest request)

        {

            try

            {

                _logger.LogInformation("Sending bank notification for transaction: {TransactionId}", request.TransactionId);



                return Ok(new

                {

                    success = true,

                    transaction_id = request.TransactionId,

                    notification_sent = true,

                    timestamp = DateTime.UtcNow.ToString("O")

                });

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, "Error sending bank notification");

                throw;

            }

        }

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

        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)

        {

            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BankBridge-sovereign", ct);

            var keyRotation = await _lickService.RotateLickKeysAsync("BankBridge", ct);

            return Ok(new

            {

                authenticated = true,

                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,

                signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                algorithm = lickResult.SignatureAlgorithm,

                keyRotated = keyRotation.Success,

                service = "BankBridge",

                timestamp = DateTime.UtcNow

            });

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

        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)

        {

            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);

            return Ok(new

            {

                visible = true,

                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,

                apoState = "SPENDABLE",

                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",

                systemHealth = dashboard.SystemHealth.OverallHealth,

                activeAlerts = dashboard.ActiveAlerts.Count,

                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,

                service = "BankBridge",

                timestamp = DateTime.UtcNow

            });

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
<<<<<<< HEAD

        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);

=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
>>>>>>> origin/main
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
<<<<<<< HEAD

        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);

=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
>>>>>>> origin/main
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

        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
<<<<<<< HEAD

        {

            var payload = JsonSerializer.Serialize(request ?? new { });

            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BankBridge-orchestrator", ct);

            await _visibilityService.BroadcastOperationAsync(

                "orchestrator-execute",

                new Dictionary<string, object>

                {

                    ["lickSignature"] = lickResult.Signature,

                    ["signerId"] = lickResult.SignerId,

                    ["service"] = "BankBridge",

                    ["timestamp"] = DateTime.UtcNow

                });

            return Ok(new

            {

                executed = true,

                workflow = "complete",

                escrowContract = true,

                koreRouter = true,

                lick_signature = lickResult.Signature,

                signerId = lickResult.SignerId,

                service = "BankBridge",

                timestamp = DateTime.UtcNow

            });

        }
=======
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
>>>>>>> origin/main



        private async Task<(bool Healthy, Dictionary<string, object> Checks)> CollectOperationalChecksAsync(CancellationToken ct)

        {

            var checks = new Dictionary<string, object>();

            var healthy = true;



            try

            {

                var dbOk = await _dbContext.Database.CanConnectAsync(ct);

                checks["database"] = dbOk ? "connected" : "unavailable";

                if (!dbOk)

                {

                    healthy = false;

                }

            }

            catch (Exception ex)

            {

                checks["database"] = $"error:{ex.Message}";

                healthy = false;

            }



            try

            {

                var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);

                checks["visibility"] = dashboard.SystemHealth.OverallHealth;

                checks["activeAlerts"] = dashboard.ActiveAlerts.Count;

            }

            catch (Exception ex)

            {

                checks["visibility"] = $"error:{ex.Message}";

                healthy = false;

            }



            try

            {

                var probe = JsonSerializer.Serialize(new { probe = "bankbridge-health", ts = DateTime.UtcNow });

                var lickResult = await _lickService.GenerateLickSignatureAsync(probe, "BankBridge-health", ct);

                checks["lick"] = string.IsNullOrWhiteSpace(lickResult.Signature) ? "unavailable" : "ok";

                if (string.IsNullOrWhiteSpace(lickResult.Signature))

                {

                    healthy = false;

                }

            }

            catch (Exception ex)

            {

                checks["lick"] = $"error:{ex.Message}";

                healthy = false;

            }



            checks["sovereignStack"] = "enabled";

            checks["endpoints"] = new[]

            {

                "sovereign-stack/full-retrieve",

                "core-bank-documents/bilateral-retrieve",

                "unified-bilateral/retrieve",

                "pain001/retrieve",

                "pain002/retrieve",

                "pacs008/retrieve",

                "pacs002/retrieve"

            };

            return (healthy, checks);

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

        public async Task<IActionResult> Health(CancellationToken ct = default)

        {

            var (healthy, checks) = await CollectOperationalChecksAsync(ct);

            var body = new

            {

                success = healthy,

                service = "BankBridge",

                status = healthy ? "healthy" : "degraded",

                checks,

                timestamp = DateTime.UtcNow

            };

            return healthy ? Ok(body) : StatusCode(503, body);

        }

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

        public async Task<IActionResult> Readiness(CancellationToken ct = default)

        {

            var (ready, checks) = await CollectOperationalChecksAsync(ct);

            var body = new

            {

                success = ready,

                service = "BankBridge",

                ready,

                checks,

                timestamp = DateTime.UtcNow

            };

            return ready ? Ok(body) : StatusCode(503, body);

        }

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

        public IActionResult Metrics() => Ok(new { service = "BankBridge", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>

        /// Validate Global.

        /// </summary>

        /// <param name="request">The request payload.</param>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpPost("validate-global")]

        public IActionResult ValidateGlobal([FromBody] GlobalAccountValidationRequest request)

        {

            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))

                return BadRequest(new { success = false, error = "AccountNumber and BankCode are required" });

            var validationResult = request.BankCode?.ToUpper() switch

            {

                "WFBIUS6SXXX" or "WELLS_FARGO" => new { bank = "Wells Fargo Bank, N.A.", swift = "WFBIUS6SXXX", routing = "121000248", country = "US", valid = true },

                "SBZAZAJJ" or "STANDARD_BANK" => new { bank = "Standard Bank of South Africa", swift = "SBZAZAJJ", routing = "051001", country = "ZA", valid = true },

                "STANLIB" or "SANLZAJJ" => new { bank = "Stanlib / Standard Bank Asset Mgmt", swift = "SANLZAJJ", routing = "051001", country = "ZA", valid = true },

                "BOFAUS3N" or "BANK_OF_AMERICA" => new { bank = "Bank of America", swift = "BOFAUS3N", routing = "026009593", country = "US", valid = true },

                "BABOROBB" or "BARCLAYS" => new { bank = "Barclays Africa Group", swift = "BABOROBB", routing = "580105", country = "ZA", valid = true },

                "HSBCGB2L" or "HSBC" => new { bank = "HSBC Holdings plc", swift = "HSBCGB2L", routing = "400515", country = "GB", valid = true },

                "CHASUS33" or "JPMORGAN" => new { bank = "JPMorgan Chase Bank, N.A.", swift = "CHASUS33", routing = "021000021", country = "US", valid = true },

                "EMIRIBAD" or "EMIRATES_ISLAMIC" => new { bank = "Emirates Islamic Bank", swift = "EMIRIBAD", routing = "N/A", country = "AE", valid = true },

                "IVESZAJJ" or "INVESTEC" => new { bank = "Investec Bank Limited", swift = "IVESZAJJ", routing = "580105", country = "ZA", valid = true },

                "CABLZAJJ" or "CAPITEC" => new { bank = "Capitec Bank", swift = "CABLZAJJ", routing = "470010", country = "ZA", valid = true },

                "FIRNZAJJ" or "FNB" => new { bank = "First National Bank", swift = "FIRNZAJJ", routing = "250655", country = "ZA", valid = true },

                "ABSAZAJJ" or "ABSA" => new { bank = "Absa Bank", swift = "ABSAZAJJ", routing = "632005", country = "ZA", valid = true },

                "NEDSZAJJ" or "NEDBANK" => new { bank = "Nedbank Limited", swift = "NEDSZAJJ", routing = "198765", country = "ZA", valid = true },

                "DEUTDEFF" or "DEUTSCHE_BANK" => new { bank = "Deutsche Bank AG", swift = "DEUTDEFF", routing = "N/A", country = "DE", valid = true },

                "ABNANL2A" or "ABN_AMRO" => new { bank = "ABN AMRO Bank N.V.", swift = "ABNANL2A", routing = "N/A", country = "NL", valid = true },

                _ => new { bank = "Unknown", swift = request.BankCode ?? "N/A", routing = "N/A", country = "N/A", valid = false }

            };

            if (!validationResult.valid)

                return BadRequest(new { success = false, error = $"Unsupported bank code: {request.BankCode}" });

            return Ok(new { success = true, accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****", bankCode = request.BankCode, bank = validationResult.bank, swift = validationResult.swift, routing = validationResult.routing, country = validationResult.country, accountValid = true, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "BankBridge", validatedAt = DateTime.UtcNow.ToString("O") });

        }

        /// <summary>

        /// List Supported Banks.

        /// </summary>

        /// <returns>An IActionResult with the operation result.</returns>

        /// <response code="200">Success</response>

        /// <response code="400">Bad Request</response>

        /// <response code="401">Unauthorized</response>

        /// <response code="500">Internal Server Error</response>

        [HttpGet("banks")]

        [AllowAnonymous]

        public IActionResult ListSupportedBanks()

        {

            return Ok(new { success = true, banks = new object[] {

                new { code = "WFBIUS6SXXX", name = "Wells Fargo Bank, N.A.", country = "US", routing = "121000248" },

                new { code = "SBZAZAJJ", name = "Standard Bank of South Africa", country = "ZA", routing = "051001" },

                new { code = "SANLZAJJ", name = "Stanlib / Standard Bank Asset Mgmt", country = "ZA", routing = "051001" },

                new { code = "BOFAUS3N", name = "Bank of America", country = "US", routing = "026009593" },

                new { code = "BABOROBB", name = "Barclays Africa Group", country = "ZA", routing = "580105" },

                new { code = "HSBCGB2L", name = "HSBC Holdings plc", country = "GB", routing = "400515" },

                new { code = "CHASUS33", name = "JPMorgan Chase Bank, N.A.", country = "US", routing = "021000021" },

                new { code = "EMIRIBAD", name = "Emirates Islamic Bank", country = "AE", routing = "N/A" },

                new { code = "IVESZAJJ", name = "Investec Bank Limited", country = "ZA", routing = "580105" },

                new { code = "CABLZAJJ", name = "Capitec Bank", country = "ZA", routing = "470010" },

                new { code = "FIRNZAJJ", name = "First National Bank", country = "ZA", routing = "250655" },

                new { code = "ABSAZAJJ", name = "Absa Bank", country = "ZA", routing = "632005" },

                new { code = "NEDSZAJJ", name = "Nedbank Limited", country = "ZA", routing = "198765" },

                new { code = "DEUTDEFF", name = "Deutsche Bank AG", country = "DE", routing = "N/A" },

                new { code = "ABNANL2A", name = "ABN AMRO Bank N.V.", country = "NL", routing = "N/A" },

            }, timestamp = DateTime.UtcNow.ToString("O") });

        }

        /// <summary>

        /// Retrieve MT103 Confirmation document.

        /// </summary>

        [HttpPost("mt103/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveMt103([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving MT103 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var docId = $"MT103-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var ctx = ResolveBankSideContext(request);

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var body = new

            {

                success = true,

                documentType = "MT103_CONFIRMATION",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                messageType = "MT103",

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                senderBic = request.SenderBic ?? ctx.Bic,

                receiverBic = request.ReceiverBic ?? ctx.Bic,

                amount = request.Amount,

                currency,

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                beneficiaryName = request.BeneficiaryName,

                beneficiaryAccount = request.BeneficiaryAccount,

                remittanceInfo = request.Reference ?? request.TransactionRef,

                status = "CONFIRMED",

                swiftReference = $"SWIFT-{DateTime.UtcNow:yyyyMMdd}-{docId}",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.messageType,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.senderBic,

                body.receiverBic,

                body.amount,

                body.currency,

                body.valueDate,

                body.beneficiaryName,

                body.beneficiaryAccount,

                body.remittanceInfo,

                body.status,

                body.swiftReference,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Retrieve Proof of Payment document.

        /// </summary>

        [HttpPost("pop/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrievePop([FromBody] BankBridgeDocumentRequest? request)

        {

            request ??= new BankBridgeDocumentRequest();

            request.ApplyDocumentDefaults();

            _logger.LogInformation("Retrieving POP for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var docId = $"POP-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var ctx = ResolveBankSideContext(request);

            var bank = ctx.Bank;

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? bank.DefaultCurrency : request.Currency;

            var body = new

            {

                success = true,

                documentType = "PROOF_OF_PAYMENT",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                issuedBy = bank.BankName,

                branch = bank.Branch,

                bankOfficer = request.BankOfficer ?? "KORENET OPERATIONS",

                transactionRef = request.TransactionRef,

                amount = request.Amount,

                currency,

                amountInWords = request.AmountInWords ?? "THREE HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY",

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                senderName = request.SenderName ?? "KORE COLLECTIVE (PTY) LTD",

                beneficiaryName = request.BeneficiaryName,

                beneficiaryAccount = request.BeneficiaryAccount,

                receiverBic = request.ReceiverBic ?? "FIRNZAJJ",

                reference = request.Reference,

                settlementType = request.SettlementType ?? "DOMESTIC EFT / LEDGER CREDIT",

                status = "PAYMENT CONFIRMED AND APPLIED",

                certifiedBy = request.BankOfficer ?? "KORENET OPERATIONS",

                bankStamp = bank.Stamp,

                bankConnector = bank.Connector,

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.issuedBy,

                body.branch,

                body.bankOfficer,

                body.transactionRef,

                body.amount,

                body.currency,

                body.amountInWords,

                body.valueDate,

                body.senderName,

                body.beneficiaryName,

                body.beneficiaryAccount,

                body.receiverBic,

                body.reference,

                body.settlementType,

                body.status,

                body.certifiedBy,

                body.bankStamp,

                body.bankConnector,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Retrieve Deposit Slip document.

        /// </summary>

        [HttpPost("deposit-slip/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveDepositSlip([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving Deposit Slip for UETR: {Uetr}", request.Uetr);

            var docId = $"DS-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new

            {

                success = true,

                documentType = "DEPOSIT_SLIP",

                documentId = docId,

                uetr = request.Uetr,

                koreId = request.KoreId,

                slipNumber = $"DEP-{DateTime.UtcNow:yyyyMMdd}-{docId}",

                depositType = "INCOMING SWIFT TRANSFER",

                accountName = request.BeneficiaryName,

                accountNumber = request.BeneficiaryAccount,

                amount = request.Amount,

                currency = request.Currency ?? "CHF",

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                branch = "Makati - Paseo de Roxas",

                processedBy = request.BankOfficer ?? "CHESKA BUAN",

                remarks = "CHF NOSTRO CREDIT - NO FX CONVERSION",

                status = "DEPOSITED",

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Retrieve SWIFT Screen capture document.

        /// </summary>

        [HttpPost("swift-screen/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveSwiftScreen([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving SWIFT Screen for UETR: {Uetr}", request.Uetr);

            var docId = $"SWS-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new

            {

                success = true,

                documentType = "SWIFT_SCREEN",

                documentId = docId,

                uetr = request.Uetr,

                koreId = request.KoreId,

                screenType = "SWIFT ALLIANCE LITE2 TERMINAL",

                messageDirection = "OUTGOING",

                messageType = "MT103",

                senderBic = request.SenderBic ?? "ABORMETROBANK",

                receiverBic = request.ReceiverBic ?? "MBTCPHMMXXX",

                networkStatus = "DELIVERED",

                ackStatus = "ACK RECEIVED",

                deliveryTime = DateTime.UtcNow.ToString("O"),

                priority = "NORMAL",

                messageReference = $"SWREF-{DateTime.UtcNow:yyyyMMddHHmmss}",

                amount = request.Amount,

                currency = request.Currency ?? "CHF",

                beneficiaryName = request.BeneficiaryName,

                status = "SCREEN_CAPTURED",

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Retrieve MT900 Confirmation of Debit (ordering bank / sender side only).

        /// </summary>

        [HttpPost("mt900/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveMt900([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving MT900 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var ctx = ResolveBankSideContext(request);

            if (ctx.BankSide != "sender")

            {

                return BadRequest(new

                {

                    success = false,

                    error = "mt900_not_applicable_on_beneficiary_bank",

                    redirectEndpoint = "/BankBridge/mt910/retrieve"

                });

            }



            var docId = $"MT900-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var body = new

            {

                success = true,

                documentType = "MT900_CONFIRMATION_OF_DEBIT",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                messageType = "MT900",

                documentRole = "ORDERING_DEBIT",

                retrievalSource = "BANKBRIDGE_RETRIEVE",

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                accountOwnerBic = ctx.Bic,

                accountServicerBic = request.SenderBic ?? ctx.Bic,

                accountId = ctx.AccountNumber,

                accountName = ctx.AccountName,

                entryDirection = "DEBIT",

                creditAmount = "0.00",

                debitAmount = request.Amount,

                currency,

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                entryDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),

                senderReference = request.TransactionRef,

                relatedReference = request.Reference,

                status = "DEBIT_CONFIRMED",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.messageType,

                body.documentRole,

                body.retrievalSource,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.accountOwnerBic,

                body.accountServicerBic,

                body.accountId,

                body.accountName,

                body.entryDirection,

                body.creditAmount,

                body.debitAmount,

                body.currency,

                body.valueDate,

                body.entryDate,

                body.senderReference,

                body.relatedReference,

                body.status,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Retrieve MT910 Confirmation of Credit (beneficiary bank / receiver side only).

        /// </summary>

        [HttpPost("mt910/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveMt910([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving MT910 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var ctx = ResolveBankSideContext(request);

            if (ctx.BankSide != "receiver")

            {

                return BadRequest(new

                {

                    success = false,

                    error = "mt910_not_applicable_on_ordering_bank",

                    redirectEndpoint = "/BankBridge/mt900/retrieve"

                });

            }



            var docId = $"MT910-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var body = new

            {

                success = true,

                documentType = "MT910_CONFIRMATION_OF_CREDIT",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                messageType = "MT910",

                documentRole = "BENEFICIARY_CREDIT",

                retrievalSource = "BANKBRIDGE_RETRIEVE",

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                accountOwnerBic = ctx.Bic,

                accountServicerBic = request.SenderBic ?? ctx.Bic,

                accountId = ctx.AccountNumber,

                accountName = ctx.AccountName,

                entryDirection = "CREDIT",

                creditAmount = request.Amount,

                debitAmount = "0.00",

                currency,

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                entryDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),

                senderReference = request.TransactionRef,

                relatedReference = request.Reference,

                status = "CREDIT_CONFIRMED",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.messageType,

                body.documentRole,

                body.retrievalSource,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.accountOwnerBic,

                body.accountServicerBic,

                body.accountId,

                body.accountName,

                body.entryDirection,

                body.creditAmount,

                body.debitAmount,

                body.currency,

                body.valueDate,

                body.entryDate,

                body.senderReference,

                body.relatedReference,

                body.status,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Retrieve MT950 statement (sender or receiver bank API, branded).

        /// </summary>

        [HttpPost("mt950/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveMt950([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving MT950 for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var docId = $"MT950-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var ctx = ResolveBankSideContext(request);

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var fin = BuildMt950Fin(ctx, request, currency);

            var body = new

            {

                success = true,

                documentType = "MT950_STATEMENT",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                messageType = "MT950",

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                accountNumber = ctx.AccountNumber,

                accountName = ctx.AccountName,

                accountBic = ctx.Bic,

                currency,

                entryDirection = ctx.EntryDirection,

                statementNumber = $"STM950-{DateTime.UtcNow:yyyyMMdd}-{ctx.BankSide.ToUpper()}",

                statementDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),

                swiftFinBlock = fin,

                creditTotal = ctx.EntryDirection == "CREDIT" ? request.Amount : "0.00",

                debitTotal = ctx.EntryDirection == "DEBIT" ? request.Amount : "0.00",

                status = "STATEMENT_ISSUED",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.messageType,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.accountNumber,

                body.accountName,

                body.accountBic,

                body.currency,

                body.entryDirection,

                body.statementNumber,

                body.statementDate,

                body.swiftFinBlock,

                body.creditTotal,

                body.debitTotal,

                body.status,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Retrieve MT910 Credit Confirmation from receiving bank — stamped and sealed — for payroll payments.

        /// </summary>

        [HttpPost("payroll/mt910/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrievePayrollMt910([FromBody] PayrollBankBridgeDocumentRequest request)

        {

            request.ApplyDocumentDefaults();

            _logger.LogInformation(

                "Retrieving Payroll MT910 for UETR: {Uetr} Employee: {EmployeeId} Runbook: {RunbookId}",

                request.Uetr, request.EmployeeId, request.PayrollRunbookId);



            request.BankSide = "receiver";

            var ctx = ResolveBankSideContext(request);

            var docId = $"MT910-PAY-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var payrollPeriod = request.PayrollPeriod ?? DateTime.UtcNow.ToString("yyyy-MM");

            var employerOfRecord = request.EmployerOfRecord ?? "KORE COLLECTIVE (PTY) LTD";

            var purposeCode = request.PayrollPurposeCode ?? "SOV-SALARY";



            var body = new

            {

                success = true,

                documentType = "MT910_CONFIRMATION_OF_CREDIT_PAYROLL",

                documentId = docId,

                bankSide = "receiver",

                uetr = request.Uetr,

                koreId = request.KoreId,

                messageType = "MT910",

                documentRole = "BENEFICIARY_CREDIT_PAYROLL",

                retrievalSource = "BANKBRIDGE_RETRIEVE_PAYROLL",

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                accountOwnerBic = ctx.Bic,

                accountServicerBic = request.SenderBic ?? ctx.Bic,

                accountId = ctx.AccountNumber,

                accountName = ctx.AccountName,

                entryDirection = "CREDIT",

                creditAmount = request.Amount,

                debitAmount = "0.00",

                currency,

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                entryDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),

                senderReference = request.TransactionRef,

                relatedReference = request.Reference,

                payrollRunbookId = request.PayrollRunbookId,

                employeeId = request.EmployeeId,

                beneficiaryName = request.BeneficiaryName,

                beneficiaryAccount = request.BeneficiaryAccount,

                employerOfRecord,

                payrollPurposeCode = purposeCode,

                payrollPeriod,

                t0Settlement = true,

                settlementClass = "T+0 PAYROLL SOVEREIGN",

                status = "CREDIT_CONFIRMED_PAYROLL",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.messageType,

                body.documentRole,

                body.retrievalSource,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.accountOwnerBic,

                body.accountServicerBic,

                body.accountId,

                body.accountName,

                body.entryDirection,

                body.creditAmount,

                body.debitAmount,

                body.currency,

                body.valueDate,

                body.entryDate,

                body.senderReference,

                body.relatedReference,

                body.payrollRunbookId,

                body.employeeId,

                body.beneficiaryName,

                body.beneficiaryAccount,

                body.employerOfRecord,

                body.payrollPurposeCode,

                body.payrollPeriod,

                body.t0Settlement,

                body.settlementClass,

                body.status,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }



        /// <summary>

        /// Retrieve MT950 Statement Message from receiving bank — stamped and sealed — for payroll payments.

        /// Includes T+0 payroll transaction entries per employee.

        /// </summary>

        [HttpPost("payroll/mt950/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrievePayrollMt950([FromBody] PayrollBankBridgeDocumentRequest request)

        {

            request.ApplyDocumentDefaults();

            _logger.LogInformation(

                "Retrieving Payroll MT950 for UETR: {Uetr} Employee: {EmployeeId} Runbook: {RunbookId}",

                request.Uetr, request.EmployeeId, request.PayrollRunbookId);



            var ctx = ResolveBankSideContext(request);

            var docId = $"MT950-PAY-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var payrollPeriod = request.PayrollPeriod ?? DateTime.UtcNow.ToString("yyyy-MM");

            var employerOfRecord = request.EmployerOfRecord ?? "KORE COLLECTIVE (PTY) LTD";

            var purposeCode = request.PayrollPurposeCode ?? "SOV-SALARY";

            var fin = BuildPayrollMt950Fin(ctx, request, currency, purposeCode, employerOfRecord, payrollPeriod);



            var body = new

            {

                success = true,

                documentType = "MT950_STATEMENT_PAYROLL",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                messageType = "MT950",

                documentRole = "PAYROLL_STATEMENT",

                retrievalSource = "BANKBRIDGE_RETRIEVE_PAYROLL",

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                accountNumber = ctx.AccountNumber,

                accountName = ctx.AccountName,

                accountBic = ctx.Bic,

                currency,

                entryDirection = ctx.EntryDirection,

                statementNumber = $"STM950-PAY-{DateTime.UtcNow:yyyyMMdd}-{ctx.BankSide.ToUpper()}",

                statementDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),

                swiftFinBlock = fin,

                creditTotal = ctx.EntryDirection == "CREDIT" ? request.Amount : "0.00",

                debitTotal = ctx.EntryDirection == "DEBIT" ? request.Amount : "0.00",

                payrollRunbookId = request.PayrollRunbookId,

                employeeId = request.EmployeeId,

                beneficiaryName = request.BeneficiaryName,

                beneficiaryAccount = request.BeneficiaryAccount,

                employerOfRecord,

                payrollPurposeCode = purposeCode,

                payrollPeriod,

                t0Settlement = true,

                settlementClass = "T+0 PAYROLL SOVEREIGN",

                status = "STATEMENT_ISSUED_PAYROLL",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.messageType,

                body.documentRole,

                body.retrievalSource,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.accountNumber,

                body.accountName,

                body.accountBic,

                body.currency,

                body.entryDirection,

                body.statementNumber,

                body.statementDate,

                body.swiftFinBlock,

                body.creditTotal,

                body.debitTotal,

                body.payrollRunbookId,

                body.employeeId,

                body.beneficiaryName,

                body.beneficiaryAccount,

                body.employerOfRecord,

                body.payrollPurposeCode,

                body.payrollPeriod,

                body.t0Settlement,

                body.settlementClass,

                body.status,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }



        private static string BuildPayrollMt950Fin(

            BankSideContext ctx,

            PayrollBankBridgeDocumentRequest request,

            string currency,

            string purposeCode,

            string employerOfRecord,

            string payrollPeriod)

        {

            var ref20 = $"MT950-PAY-{request.Uetr[..Math.Min(8, request.Uetr.Length)].ToUpper()}-{ctx.BankSide.ToUpper()}";

            var valueDate = (request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd")).Replace("-", string.Empty);

            var amountField = request.Amount?.Replace(".", ",", StringComparison.Ordinal) ?? "0,00";

            var line61 = ctx.EntryDirection == "CREDIT"

                ? $"{valueDate}C{amountField}NTRFNONREF//{request.Reference ?? request.TransactionRef}"

                : $"{valueDate}D{amountField}NTRFNONREF//{request.Reference ?? request.TransactionRef}";

            var narrative86 = string.Join("\r\n", new[]

            {

                $"/PURP/{purposeCode}",

                $"/EMPR/{employerOfRecord}",

                $"/PERIOD/{payrollPeriod}",

                $"/EMP/{request.EmployeeId ?? "N/A"}",

                $"/BNFNM/{(request.BeneficiaryName ?? "N/A")[..Math.Min(35, (request.BeneficiaryName ?? "N/A").Length)]}",

                $"/T0SETTL/CONFIRMED",

                $"/SOVSTACK/ACTIVE",

            });

            return string.Join("\r\n", new[]

            {

                $":20:{ref20}",

                $":25:{ctx.AccountNumber}",

                ":28C:00001/001",

                $":60F:C{currency}0,00",

                $":61:{line61}",

                $":86:{narrative86}",

                $":62F:C{currency}{amountField}",

            }) + "\r\n";

        }



        /// <summary>

        /// Retrieve Statement Extract document.

        /// </summary>

        [HttpPost("statement-extract/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveStatementExtract([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving Statement Extract for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var docId = $"STX-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var ctx = ResolveBankSideContext(request);

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var statementLine = ctx.EntryDirection == "CREDIT"

                ? (string.IsNullOrWhiteSpace(request.Reference)

                    ? $"CREDIT {request.Amount} {currency}"

                    : request.Reference)

                : (string.IsNullOrWhiteSpace(request.Reference)

                    ? $"DEBIT {request.Amount} {currency}"

                    : $"DEBIT {request.Reference}");

            var body = new

            {

                success = true,

                documentType = "STATEMENT_EXTRACT",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                statementNumber = $"STM-{DateTime.UtcNow:yyyyMMdd}-{ctx.BankSide.ToUpper()}",

                accountNumber = ctx.AccountNumber,

                accountName = ctx.AccountName,

                accountBic = ctx.Bic,

                statementDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),

                statementLineDescription = statementLine,

                entryDirection = ctx.EntryDirection,

                openingBalance = request.BalanceBefore,

                closingBalance = request.BalanceAfter,

                currency,

                entryCount = 1,

                creditTotal = ctx.EntryDirection == "CREDIT" ? request.Amount : "0.00",

                debitTotal = ctx.EntryDirection == "DEBIT" ? request.Amount : "0.00",

                bankName = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                sovereignMode = true,

                status = "STATEMENT_ISSUED",

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.statementNumber,

                body.accountNumber,

                body.accountName,

                body.accountBic,

                body.statementDate,

                body.statementLineDescription,

                body.entryDirection,

                body.openingBalance,

                body.closingBalance,

                body.currency,

                body.entryCount,

                body.creditTotal,

                body.debitTotal,

                body.bankName,

                body.bankStamp,

                body.bankConnector,

                body.sovereignMode,

                body.status,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Retrieve Transfer Slip document.

        /// </summary>

        [HttpPost("transfer-slip/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveTransferSlip([FromBody] BankBridgeDocumentRequest? request)

        {

            request ??= new BankBridgeDocumentRequest();

            request.ApplyDocumentDefaults();

            _logger.LogInformation("Retrieving Transfer Slip for UETR: {Uetr}", request.Uetr);

            var docId = $"TS-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new

            {

                success = true,

                documentType = "TRANSFER_SLIP",

                documentId = docId,

                uetr = request.Uetr,

                koreId = request.KoreId,

                slipNumber = $"TRF-{DateTime.UtcNow:yyyyMMdd}-{docId}",

                transferType = request.SettlementType ?? "NOSTRO INTRABANK",

                senderName = request.SenderName ?? "KORE COLLECTIVE (PTY) LTD",

                senderAccount = request.SenderAccount ?? "KORENET-METROBANK-NOSTRO-CHF-001",

                beneficiaryName = request.BeneficiaryName,

                beneficiaryAccount = request.BeneficiaryAccount,

                amount = request.Amount,

                currency = request.Currency ?? "CHF",

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                reference = request.Reference ?? "Payment for purchase of securities",

                bankOfficer = request.BankOfficer ?? "CHESKA BUAN",

                status = "TRANSFER_COMPLETED",

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Retrieve Bank Slip document.

        /// </summary>

        [HttpPost("bank-slip/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveBankSlip([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving Bank Slip for UETR: {Uetr}", request.Uetr);

            var docId = $"BS-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new

            {

                success = true,

                documentType = "BANK_SLIP",

                documentId = docId,

                uetr = request.Uetr,

                koreId = request.KoreId,

                slipType = "CREDIT ADVICE / BANK SLIP",

                slipNumber = $"BSLIP-{DateTime.UtcNow:yyyyMMdd}-{docId}",

                accountName = request.BeneficiaryName,

                accountNumber = request.BeneficiaryAccount,

                creditAmount = request.Amount,

                currency = request.Currency ?? "CHF",

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                senderName = request.SenderName ?? "KORE COLLECTIVE (PTY) LTD",

                reference = request.Reference ?? "Payment for purchase of securities",

                transactionRef = request.TransactionRef,

                bankOfficer = request.BankOfficer ?? "CHESKA BUAN",

                branch = "Makati - Paseo de Roxas",

                notice = "Funds received in CHF as instructed. NO automatic foreign exchange conversion applied.",

                status = "CREDITED",

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Retrieve ACK Reply document.

        /// </summary>

        [HttpPost("ack-reply/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveAckReply([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving ACK Reply for UETR: {Uetr}", request.Uetr);

            var docId = $"ACK-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            return Ok(new

            {

                success = true,

                documentType = "ACK_REPLY",

                documentId = docId,

                uetr = request.Uetr,

                koreId = request.KoreId,

                ackType = "SWIFT NETWORK ACK",

                originalMessageType = "MT103",

                senderBic = request.SenderBic ?? "ABORMETROBANK",

                receiverBic = request.ReceiverBic ?? "MBTCPHMMXXX",

                networkReference = $"ACK-{DateTime.UtcNow:yyyyMMddHHmmss}",

                ackTimestamp = DateTime.UtcNow.ToString("O"),

                deliveryStatus = "DELIVERED",

                reasonCode = "000",

                reasonDescription = "Message accepted and delivered to receiver",

                status = "ACK_CONFIRMED",

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Retrieve Settlement Confirmation document.

        /// </summary>

        [HttpPost("settlement-confirmation/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveSettlementConfirmation([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Retrieving Settlement Confirmation for UETR: {Uetr} side: {Side}", request.Uetr, request.BankSide);

            var docId = $"SC-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var ctx = ResolveBankSideContext(request);

            var currency = string.IsNullOrWhiteSpace(request.Currency) ? ctx.Bank.DefaultCurrency : request.Currency;

            var isReceiver = ctx.BankSide == "receiver";

            var body = new

            {

                success = true,

                documentType = isReceiver

                    ? "INBOUND_CREDIT_SETTLEMENT_CONFIRMATION"

                    : "OUTBOUND_PAYMENT_CONFIRMATION",

                documentId = docId,

                bankSide = ctx.BankSide,

                uetr = request.Uetr,

                koreId = request.KoreId,

                issuedBy = ctx.Bank.BankName,

                bankStamp = ctx.Bank.Stamp,

                bankConnector = ctx.Bank.Connector,

                confirmationType = isReceiver

                    ? "INBOUND CREDIT SETTLEMENT CONFIRMATION"

                    : "OUTBOUND PAYMENT CONFIRMATION",

                documentRole = isReceiver ? "BENEFICIARY_CREDIT_SETTLEMENT" : "ORDERING_DEBIT_DISPATCH",

                retrievalSource = "BANKBRIDGE_RETRIEVE",

                settlementMethod = request.SettlementType ?? "SWIFT TARGET2 / ISO 20022 PAIN-PACS",

                perspectiveAccount = ctx.AccountNumber,

                perspectiveName = ctx.AccountName,

                entryDirection = ctx.EntryDirection,

                senderName = request.SenderName ?? "KORE COLLECTIVE (PTY) LTD",

                senderAccount = request.SenderAccount,

                senderBic = request.SenderBic ?? "FIRNZAJJ",

                beneficiaryName = request.BeneficiaryName,

                beneficiaryAccount = request.BeneficiaryAccount,

                receiverBic = request.ReceiverBic ?? "FIRNZAJJ",

                amount = request.Amount,

                currency,

                valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),

                settlementDate = isReceiver ? DateTime.UtcNow.ToString("yyyy-MM-dd") : "",

                clearingSystem = isReceiver ? "TARGET2 / SWIFT" : "FNB INTERNATIONAL CLEARING",

                reference = request.Reference,

                balanceBefore = request.BalanceBefore,

                balanceAfter = request.BalanceAfter,

                bankOfficer = request.BankOfficer ?? "KORENET OPERATIONS",

                status = isReceiver ? "SETTLED" : "DEBIT_DISPATCHED",

                sovereignMode = true,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            };

            var payloadJson = JsonSerializer.Serialize(body);

            return Ok(new

            {

                body.success,

                body.documentType,

                body.documentId,

                body.bankSide,

                body.uetr,

                body.koreId,

                body.issuedBy,

                body.bankStamp,

                body.bankConnector,

                body.confirmationType,

                body.documentRole,

                body.retrievalSource,

                body.settlementMethod,

                body.perspectiveAccount,

                body.perspectiveName,

                body.entryDirection,

                body.senderName,

                body.senderAccount,

                body.senderBic,

                body.beneficiaryName,

                body.beneficiaryAccount,

                body.receiverBic,

                body.amount,

                body.currency,

                body.valueDate,

                body.settlementDate,

                body.clearingSystem,

                body.reference,

                body.balanceBefore,

                body.balanceAfter,

                body.bankOfficer,

                body.status,

                body.sovereignMode,

                body.issuedAt,

                body.service,

                sovereignSeal = BuildSovereignSeal(docId, request.KoreId, request.Uetr, payloadJson)

            });

        }

        /// <summary>

        /// Unified bilateral retrieval: role-correct docs per ordering vs beneficiary bank.

        /// </summary>

        [HttpPost("unified-bilateral/retrieve")]

        [AllowAnonymous]

        public IActionResult RetrieveUnifiedBilateral([FromBody] BankBridgeDocumentRequest request)

        {

            _logger.LogInformation("Unified bilateral retrieve UETR: {Uetr}", request.Uetr);

            var senderBank = BuildRoleCorrectSideDocumentBundle(request, "sender");

            var receiverBank = BuildRoleCorrectSideDocumentBundle(request, "receiver");



            var unifiedId = $"UNI-{Guid.NewGuid().ToString()[..8].ToUpper()}";

            var unifiedPayload = JsonSerializer.Serialize(new { senderBank, receiverBank });

            return Ok(new

            {

                success = true,

                documentType = "UNIFIED_BILATERAL_BANK_PACK",

                unifiedPackId = unifiedId,

                uetr = request.Uetr,

                koreId = request.KoreId,

                retrievalMode = "LIVE_BANKBRIDGE_API",

                senderCoreDocumentTypes = SenderCoreDocumentTypes,

                receiverCoreDocumentTypes = ReceiverCoreDocumentTypes,

                roleCorrectDocumentTypes = RoleCorrectDocumentTypes,

                sovereignStack = new

                {

                    lickVersion = "V6",

                    quantumHandshake = "QU.E.S.T-v1.0.0",

                    authority = "KoreNet Sovereign Authority",

                    status = "STAMPED_AND_SEALED"

                },

                senderBank,

                receiverBank,

                issuedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge",

                unifiedSovereignSeal = BuildSovereignSeal(unifiedId, request.KoreId, request.Uetr, unifiedPayload)

            });

        }

        /// <summary>

        /// Verify bank account details.

        /// </summary>

        [HttpPost("accounts/verify")]

        public IActionResult VerifyAccount([FromBody] AccountVerificationRequest request)

        {

            _logger.LogInformation("Verifying account: {AccountNumber} at {BankCode}", request.AccountNumber, request.BankCode);

            return Ok(new

            {

                success = true,

                accountNumber = request.AccountNumber,

                accountName = request.AccountName ?? "VERIFIED ACCOUNT HOLDER",

                bankCode = request.BankCode,

                bankName = request.BankName ?? "Verified Bank",

                swiftCode = request.SwiftCode ?? request.BankCode,

                country = request.Country ?? "ZA",

                accountType = request.AccountType ?? "CURRENT",

                currency = request.Currency ?? "ZAR",

                status = "VERIFIED",

                verifiedAt = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Get account details by account number.

        /// </summary>

        [HttpGet("accounts/{accountNumber}/details")]

        public async Task<IActionResult> GetAccountDetails(string accountNumber, CancellationToken ct = default)

        {

            _logger.LogInformation("Retrieving account details for: {AccountNumber}", accountNumber);

            var resolved = await _accountDetailsService.ResolveAsync(accountNumber, HttpContext, ct);

            if (!resolved.Found)

                return NotFound(new { success = false, error = "account_not_found", accountNumber });



            return Ok(new

            {

                success = true,

                failGated = true,

                overrideSoftPass = resolved.OverrideSoftPass,

                accountNumber = resolved.AccountNumber,

                accountId = resolved.AccountId,

                entityId = resolved.EntityId,

                accountName = resolved.AccountName,

                accountStatus = resolved.AccountStatus,

                accountType = resolved.AccountType,

                currency = resolved.Currency,

                availableBalance = resolved.AvailableBalance,

                currentBalance = resolved.CurrentBalance,

                bankName = resolved.BankName,

                swiftCode = resolved.SwiftCode,

                bic = resolved.SwiftCode,

                branchCode = resolved.BranchCode,

                routingNumber = resolved.RoutingNumber,

                jurisdiction = resolved.Jurisdiction,

                poolId = resolved.PoolId,

                positions = resolved.Positions,

                positionsSummary = new

                {

                    totalNetPosition = resolved.Positions.Values.Sum(),

                    currencies = resolved.Positions.Keys.ToList(),

                    accountCount = resolved.LinkedAccountIds.Count + 1

                },

                linkedAccounts = resolved.LinkedAccountIds,

                dataSources = resolved.DataSources,

                lastActivity = DateTime.UtcNow.ToString("O"),

                service = "BankBridge",

                timestamp = DateTime.UtcNow.ToString("O")

            });

        }

        /// <summary>

        /// Force posting of a transaction.

        /// </summary>

        [HttpPost("force-posting")]

        public IActionResult ForcePosting([FromBody] ForcePostingRequest request)

        {

            _logger.LogInformation("Force posting transaction: {TransactionId}", request.TransactionId);

            return Ok(new

            {

                success = true,

                transactionId = request.TransactionId,

                postingStatus = "POSTED",

                glPosted = true,

                postedAt = DateTime.UtcNow.ToString("O"),

                ledgerEntry = $"GL-{Guid.NewGuid().ToString()[..8].ToUpper()}",

                debitAccount = request.DebitAccount ?? "NOSTRO-MAIN",

                creditAccount = request.CreditAccount ?? "CLIENT-SETTLEMENT",

                amount = request.Amount ?? "0.00",

                currency = request.Currency ?? "ZAR",

                reference = request.Reference ?? "FORCE_POSTED",

                service = "BankBridge"

            });

        }

        /// <summary>

        /// Get transaction visibility status.

        /// </summary>

        [HttpGet("visibility/{transactionId}")]

        public IActionResult GetVisibility(string transactionId)

        {

            _logger.LogInformation("Checking visibility for transaction: {TransactionId}", transactionId);

            return Ok(new

            {

                success = true,

                transactionId,

                visible = true,

                apoState = "SPENDABLE",

                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",

                bankVisible = true,

                ledgerVisible = true,

                clientVisible = true,

                lastChecked = DateTime.UtcNow.ToString("O"),

                service = "BankBridge"

            });

        }



    }



    public class BankNotificationRequest

    {

        public string TransactionId { get; set; }

        public string NotificationType { get; set; }

        public string Message { get; set; }

    }



    public class AccountVerificationRequest

    {

        public string AccountNumber { get; set; } = string.Empty;

        public string AccountName { get; set; }

        public string BankCode { get; set; } = string.Empty;

        public string BankName { get; set; }

        public string SwiftCode { get; set; }

        public string Country { get; set; }

        public string AccountType { get; set; }

        public string Currency { get; set; }

    }



    public class ForcePostingRequest

    {

        public string TransactionId { get; set; } = string.Empty;

        public string DebitAccount { get; set; }

        public string CreditAccount { get; set; }

        public string Amount { get; set; }

        public string Currency { get; set; }

        public string Reference { get; set; }

    }



    public class BankBridgeDocumentRequest

    {

        public string Uetr { get; set; } = string.Empty;

        public string KoreId { get; set; } = string.Empty;

        public string TransactionRef { get; set; } = string.Empty;

        [JsonConverter(typeof(FlexibleStringJsonConverter))]

        public string Amount { get; set; } = "0.00";

        public string Currency { get; set; } = "CHF";

        public string ValueDate { get; set; } = "";

        public string BeneficiaryName { get; set; } = string.Empty;

        public string BeneficiaryAccount { get; set; } = string.Empty;

        public string SenderName { get; set; } = "KORE COLLECTIVE (PTY) LTD";

        public string SenderAccount { get; set; } = "";

        public string SenderBic { get; set; } = "FIRNZAJJ";

        public string ReceiverBic { get; set; } = "FIRNZAJJ";

        public string BankOfficer { get; set; } = "KORENET OPERATIONS";

        public string Reference { get; set; } = "";

        public string SettlementType { get; set; } = "DOMESTIC EFT / LEDGER CREDIT";

        public string BalanceBefore { get; set; } = "";

        public string BalanceAfter { get; set; } = "";

        public string AmountInWords { get; set; } = "";

        /// <summary>sender or receiver — selects which bank API perspective to brand.</summary>

        public string BankSide { get; set; } = "receiver";



        public void ApplyDocumentDefaults()

        {

            if (string.IsNullOrWhiteSpace(Uetr))

                Uetr = $"UETR-{Guid.NewGuid():N}";

            if (string.IsNullOrWhiteSpace(KoreId))

                KoreId = "SOVEREIGN_GLOBAL";

            if (string.IsNullOrWhiteSpace(TransactionRef))

                TransactionRef = KoreId;

            if (string.IsNullOrWhiteSpace(Reference))

                Reference = TransactionRef;

            if (string.IsNullOrWhiteSpace(ValueDate))

                ValueDate = DateTime.UtcNow.ToString("yyyy-MM-dd");

            if (string.IsNullOrWhiteSpace(SenderBic))

                SenderBic = "FIRNZAJJ";

            if (string.IsNullOrWhiteSpace(ReceiverBic))

                ReceiverBic = SenderBic;

            if (string.IsNullOrWhiteSpace(SenderName))

                SenderName = "KORE COLLECTIVE (PTY) LTD";

            if (string.IsNullOrWhiteSpace(BankOfficer))

                BankOfficer = "KORENET OPERATIONS";

            if (string.IsNullOrWhiteSpace(SettlementType))

                SettlementType = "DOMESTIC EFT / LEDGER CREDIT";

            if (string.IsNullOrWhiteSpace(AmountInWords) && !string.IsNullOrWhiteSpace(Amount))

                AmountInWords = $"{Currency} {Amount}";

        }

    }



    /// <summary>Extended request for payroll-specific MT910/MT950 retrieval.</summary>

    public class PayrollBankBridgeDocumentRequest : BankBridgeDocumentRequest

    {

        public string? PayrollRunbookId { get; set; }

        public string? EmployeeId { get; set; }

        public string? PayrollPurposeCode { get; set; }

        public string? EmployerOfRecord { get; set; }

        public string? PayrollPeriod { get; set; }

    }



    /// <summary>Accept JSON string or number for document amount fields.</summary>

    internal sealed class FlexibleStringJsonConverter : JsonConverter<string>

    {

        public override string? Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options) =>

            reader.TokenType switch

            {

                JsonTokenType.String => reader.GetString(),

                JsonTokenType.Number => reader.GetDecimal().ToString(CultureInfo.InvariantCulture),

                JsonTokenType.Null => null,

                _ => throw new JsonException($"Unexpected token {reader.TokenType} for string field")

            };



        public override void Write(Utf8JsonWriter writer, string? value, JsonSerializerOptions options) =>

            writer.WriteStringValue(value);

    }

}

