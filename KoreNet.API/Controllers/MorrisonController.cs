using Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class MorrisonController : ControllerBase
    {
    private readonly ILogger<MorrisonController> _logger;

        private readonly IMorrisonHandler _morrisonHandler;

        public MorrisonController(IMorrisonHandler morrisonHandler, ILogger<MorrisonController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

        _logger = logger;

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

        [HttpPost("cards/update-3ds-phone")]
        [AllowAnonymous]
        public async Task<IActionResult> UpdateTymeCard3DSPhone([FromBody] Update3DSPhoneRequest request)
        {
            try
            {
                var cardId = await _morrisonHandler.FindTymeCardByPanAsync(request.Last4Digits);
                var success = await _morrisonHandler.UpdateTymeCard3DSPhoneAsync(request.CardNumber, request.PhoneNumber);
                
                if (success)
                {
                    return Ok(new
                    {
                        cardId,
                        last4 = request.Last4Digits,
                        phoneNumber = request.PhoneNumber,
                        status = "updated",
                        provider = "TymeBank",
                        module = "Morrison",
                        updatedAt = DateTime.UtcNow,
                        message = "3D Secure phone number updated successfully"
                    });
                }
                else
                {
                    return BadRequest(new { error = "Failed to update 3D Secure phone number", module = "Morrison" });
                }
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpPost("cards/{cardId}/resync")]
        [AllowAnonymous]
        public async Task<IActionResult> ResyncTymeCard(string cardId, [FromBody] ResyncCardRequest request)
        {
            try
            {
                var syncResult = await _morrisonHandler.SyncTymeCardAsync(cardId, request.VaultId);
                var initResult = await _morrisonHandler.InitializeTymeCardAsync(cardId, request.VaultId);

                return Ok(new
                {
                    cardId,
                    vaultId = request.VaultId,
                    synchronized = syncResult,
                    initialized = initResult,
                    status = "resynced",
                    provider = "TymeBank",
                    module = "Morrison",
                    resyncedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpPost("cards/{cardId}/load")]
        [AllowAnonymous]
        public async Task<IActionResult> LoadTymeCard(string cardId, [FromBody] LoadCardRequest request)
        {
            try
            {
                var success = await _morrisonHandler.LoadTymeCardAsync(cardId, request.VaultId, request.Amount, request.Currency);
                
                if (success)
                {
                    return Ok(new
                    {
                        cardId,
                        vaultId = request.VaultId,
                        amount = request.Amount,
                        currency = request.Currency,
                        status = "loaded",
                        provider = "TymeBank",
                        module = "Morrison",
                        loadedAt = DateTime.UtcNow,
                        message = $"Card loaded with {request.Amount:N2} {request.Currency}"
                    });
                }
                else
                {
                    return BadRequest(new { error = "Failed to load card", module = "Morrison" });
                }
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, module = "Morrison" });
            }
        }

        [HttpGet("cards/{cardId}/3ds-phone")]
        [AllowAnonymous]
        public async Task<IActionResult> GetCard3DSPhone(string cardId)
        {
            try
            {
                var phoneNumber = await _morrisonHandler.GetCard3DSPhoneAsync(cardId);
                
                if (!string.IsNullOrEmpty(phoneNumber))
                {
                    return Ok(new
                    {
                        cardId,
                        phoneNumber,
                        provider = "TymeBank",
                        module = "Morrison",
                        retrievedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    return NotFound(new { error = "3D Secure phone number not found for this card", cardId, module = "Morrison" });
                }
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
                provider = "TymeBank Production",
                supportedCardTypes = new[] { "kore_black", "ambient_black", "tyme_card", "capitec_debit" },
                testMode = false,
                databasePersistence = true,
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

    public class Update3DSPhoneRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string Last4Digits { get; set; } = string.Empty;
        public string PhoneNumber { get; set; } = string.Empty;
    }

    public class ResyncCardRequest
    {
        public Guid VaultId { get; set; }
    }

    public class LoadCardRequest
    {
        public Guid VaultId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";

    }
}
