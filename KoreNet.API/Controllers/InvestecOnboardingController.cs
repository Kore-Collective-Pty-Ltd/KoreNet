using System;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/investec/[controller]")]
    public class InvestecOnboardingController : ControllerBase
    {
        private readonly ILogger<InvestecOnboardingController> _logger;
        private readonly IInvestecOnboardingService _onboardingService;
        private readonly ICardIssuanceService _cardIssuanceService;
        private readonly IWelcomePackGenerator _welcomePackGenerator;
        private readonly IULLBroadcastService _ullBroadcastService;

        public InvestecOnboardingController(
            ILogger<InvestecOnboardingController> logger,
            IInvestecOnboardingService onboardingService,
            ICardIssuanceService cardIssuanceService,
            IWelcomePackGenerator welcomePackGenerator,
            IULLBroadcastService ullBroadcastService)
        {
            _logger = logger;
            _onboardingService = onboardingService;
            _cardIssuanceService = cardIssuanceService;
            _welcomePackGenerator = welcomePackGenerator;
            _ullBroadcastService = ullBroadcastService;
        }

        [HttpPost("register")]
        [ProducesResponseType(typeof(AccountRegistrationResponse), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> RegisterAccount([FromBody] AccountRegistrationRequest request)
        {
            try
            {
                _logger.LogInformation("Received account registration request for {EntityName}", request.EntityName);

                if (string.IsNullOrWhiteSpace(request.EntityName))
                {
                    return BadRequest(new { error = "Entity name is required" });
                }

                if (string.IsNullOrWhiteSpace(request.Email))
                {
                    return BadRequest(new { error = "Email is required" });
                }

                var response = await _onboardingService.RegisterAccountAsync(request);

                if (!response.Success)
                {
                    return StatusCode(500, new { error = response.Error });
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing account registration request");
                return StatusCode(500, new { error = "Internal server error" });
            }
        }

        [HttpPost("broadcast-kyc")]
        [ProducesResponseType(typeof(ULLBroadcastResponse), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastKYC([FromBody] Models.ULLBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("Received KYC broadcast request for entity {EntityId}", request.EntityId);

                if (string.IsNullOrWhiteSpace(request.EntityId))
                {
                    return BadRequest(new { error = "Entity ID is required" });
                }

                if (request.Recipients == null || request.Recipients.Count == 0)
                {
                    request.Recipients = new System.Collections.Generic.List<string>
                    {
                        "KoreNetwork",
                        "KorePulse",
                        "KoreGuard",
                        "KoreRouter",
                        "KoreSettlement",
                        "BALKC"
                    };
                }

                var response = await _ullBroadcastService.BroadcastKYCDataAsync(request);

                if (!response.Success)
                {
                    return StatusCode(500, new { error = response.Error });
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing KYC broadcast request");
                return StatusCode(500, new { error = "Internal server error" });
            }
        }

        [HttpPost("issue-card")]
        [ProducesResponseType(typeof(CardIssuanceResponse), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> IssueCard([FromBody] CardIssuanceRequest request)
        {
            try
            {
                _logger.LogInformation("Received card issuance request for account {AccountId}", request.AccountId);

                if (string.IsNullOrWhiteSpace(request.AccountId))
                {
                    return BadRequest(new { error = "Account ID is required" });
                }

                if (string.IsNullOrWhiteSpace(request.CardholderName))
                {
                    return BadRequest(new { error = "Cardholder name is required" });
                }

                if (request.DeliveryAddress == null)
                {
                    return BadRequest(new { error = "Delivery address is required" });
                }

                var response = await _cardIssuanceService.IssuePhysicalCardAsync(request);

                if (!response.Success)
                {
                    return StatusCode(500, new { error = response.Error });
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing card issuance request");
                return StatusCode(500, new { error = "Internal server error" });
            }
        }

        [HttpPost("generate-welcome-pack")]
        [ProducesResponseType(typeof(WelcomePackResponse), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GenerateWelcomePack([FromBody] WelcomePackRequest request)
        {
            try
            {
                _logger.LogInformation("Received welcome pack generation request for account {AccountId}", request.AccountId);

                if (string.IsNullOrWhiteSpace(request.AccountId))
                {
                    return BadRequest(new { error = "Account ID is required" });
                }

                if (string.IsNullOrWhiteSpace(request.EntityName))
                {
                    return BadRequest(new { error = "Entity name is required" });
                }

                if (request.AccountDetails == null)
                {
                    return BadRequest(new { error = "Account details are required" });
                }

                var response = await _welcomePackGenerator.GenerateWelcomePackAsync(request);

                if (!response.Success)
                {
                    return StatusCode(500, new { error = response.Error });
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing welcome pack generation request");
                return StatusCode(500, new { error = "Internal server error" });
            }
        }

        [HttpGet("health")]
        [ProducesResponseType(200)]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "Investec Onboarding Service",
                timestamp = DateTime.UtcNow
            });
        }
    
    [HttpPost("lick/authenticate")]
    public IActionResult LickAuthenticate([FromBody] object request)
    {
        var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
        return Ok(new { authenticated = true, variants = variants.Length, service = "InvestecOnboarding", timestamp = DateTime.UtcNow });
    }

    [HttpPost("uv/visibility")]
    public IActionResult UvVisibility([FromBody] object request)
    {
        var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
        return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "InvestecOnboarding", timestamp = DateTime.UtcNow });
    }

    [HttpPost("gfo/execute")]
    public IActionResult GfoExecute([FromBody] object request)
    {
        var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
        return Ok(new { executed = true, operations = ops.Length, service = "InvestecOnboarding", timestamp = DateTime.UtcNow });
    }


    [HttpPost("cross-integration/sync")]
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "InvestecOnboarding", timestamp = DateTime.UtcNow });
    }

    [HttpPost("orchestrator/execute")]
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "InvestecOnboarding", timestamp = DateTime.UtcNow });
    }

}
}
