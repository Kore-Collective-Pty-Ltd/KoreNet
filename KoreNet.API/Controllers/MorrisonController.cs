using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class MorrisonController : ControllerBase
    {
        private readonly IMorrisonHandler _morrisonHandler;

        public MorrisonController(IMorrisonHandler morrisonHandler)
        {
            _morrisonHandler = morrisonHandler;
        }

        [HttpPost("{vaultId}/issue-kore-black")]
        public async Task<IActionResult> IssueKoreBlackCard(Guid vaultId, [FromBody] MorrisonCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.IssueKoreBlackCardAsync(vaultId, request.CardholderName);
                return Ok(new
                {
                    cardId,
                    cardType = "kore_black",
                    cardholderName = request.CardholderName,
                    status = "issued",
                    provider = "Ultra Virtual Cards (Test)",
                    module = "Morrison"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpPost("{vaultId}/issue-ambient-black")]
        public async Task<IActionResult> IssueAmbientBlackCard(Guid vaultId, [FromBody] MorrisonCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.IssueAmbientBlackCardAsync(vaultId, request.CardholderName);
                return Ok(new
                {
                    cardId,
                    cardType = "ambient_black",
                    cardholderName = request.CardholderName,
                    status = "issued",
                    provider = "Ultra Virtual Cards (Test)",
                    module = "Morrison"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpGet("{vaultId}/cards")]
        [AllowAnonymous]
        public async Task<IActionResult> GetIssuedCards(Guid vaultId)
        {
            try
            {
                var cards = await _morrisonHandler.GetIssuedCardsAsync(vaultId);
                return Ok(new { vaultId, cards, module = "Morrison" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpGet("cards/{cardId}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCardDetails(string cardId)
        {
            try
            {
                var cardDetails = await _morrisonHandler.GetCardDetailsAsync(cardId);
                return Ok(cardDetails);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpPost("{vaultId}/validate-issuance")]
        [AllowAnonymous]
        public async Task<IActionResult> ValidateCardIssuance(Guid vaultId, [FromBody] ValidateIssuanceRequest request)
        {
            try
            {
                var isValid = await _morrisonHandler.ValidateCardIssuanceAsync(vaultId, request.CardType);
                return Ok(new { vaultId, cardType = request.CardType, isValid, module = "Morrison" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpPost("{vaultId}/pair-tyme-card")]
        [AllowAnonymous]
        public async Task<IActionResult> PairTymeCard(Guid vaultId, [FromBody] PairTymeCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.PairTymeCardAsync(
                    vaultId,
                    request.CardNumber,
                    request.ExpiryDate,
                    request.CVV,
                    request.CardholderName
                );

                var syncResult = await _morrisonHandler.SyncTymeCardAsync(cardId, vaultId);
                var initResult = await _morrisonHandler.InitializeTymeCardAsync(cardId, vaultId);

                return Ok(new
                {
                    cardId,
                    cardType = "tyme_card",
                    cardholderName = request.CardholderName,
                    status = "paired_and_initialized",
                    provider = "TymeBank",
                    module = "Morrison",
                    synchronized = syncResult,
                    initialized = initResult,
                    bankAccount = "510-022-85785",
                    branchCode = "678910"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpPost("{vaultId}/pair-capitec-card")]
        [AllowAnonymous]
        public async Task<IActionResult> PairCapitecCard(string vaultId, [FromBody] PairCapitecCardRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.PairCapitecCardAsync(
                    vaultId,
                    request.CardNumber,
                    request.ExpiryDate,
                    request.CVV,
                    request.CardholderName,
                    request.SavingsAccount
                );

                var syncResult = await _morrisonHandler.SyncCapitecCardAsync(cardId, vaultId);
                var initResult = await _morrisonHandler.InitializeCapitecCardAsync(cardId, vaultId);

                return Ok(new
                {
                    cardId,
                    cardType = "capitec_debit",
                    cardholderName = request.CardholderName,
                    status = "paired_and_initialized",
                    provider = "Capitec",
                    module = "Morrison",
                    custodian = "Bergman",
                    synchronized = syncResult,
                    initialized = initResult,
                    savingsAccount = request.SavingsAccount,
                    vaultId = vaultId,
                    primaryFundingSource = true
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpGet("test")]
        [AllowAnonymous]
        public IActionResult TestMorrisonModule()
        {
            return Ok(new
            {
                module = "Morrison",
                status = "Active",
                provider = "Ultra Virtual Cards (Test)",
                supportedCardTypes = new[] { "kore_black", "ambient_black", "tyme_card", "capitec_debit" },
                testMode = false,
                timestamp = DateTime.UtcNow
            });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Morrison",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Morrison",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Morrison",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class MorrisonCardRequest
    {
        public string CardholderName { get; set; } = string.Empty;
    }

    public class ValidateIssuanceRequest
    {
        public string CardType { get; set; } = string.Empty;
    }

    public class PairTymeCardRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
    }

    public class PairCapitecCardRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public string SavingsAccount { get; set; } = string.Empty;
    }
}
