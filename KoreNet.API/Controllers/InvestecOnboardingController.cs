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

    }
}
