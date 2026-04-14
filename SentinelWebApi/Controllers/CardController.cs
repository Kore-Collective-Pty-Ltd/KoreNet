using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class CardController : ControllerBase
{
    private readonly ILogger<CardController> _logger;
    private readonly ICardIssuanceService _cardService;

    public CardController(ILogger<CardController> logger, ICardIssuanceService cardService)
    {
        _logger = logger;
        _cardService = cardService;
    }

    /// <summary>
    /// Issue Card.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("issue")]
    public async Task<IActionResult> IssueCard([FromBody] CardIssuanceRequest request)
    {
        try
        {
            var cardId = await _cardService.IssueCard(request);
            return Ok(new { CardId = cardId, Status = "Issued", Type = request.CardType });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing card");
            return StatusCode(500, new { error = "Card issuance failed" });
        }
    }

    /// <summary>
    /// Get Active Cards.
    /// </summary>
    /// <param name="vaultId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("active/{vaultId}")]
    public async Task<IActionResult> GetActiveCards(string vaultId)
    {
        try
        {
            var cards = await _cardService.GetActiveCards(vaultId);
            return Ok(new { Cards = cards, Count = cards.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving active cards");
            return StatusCode(500, new { error = "Failed to retrieve cards" });
        }
    }

    /// <summary>
    /// Deactivate Card.
    /// </summary>
    /// <param name="cardId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("deactivate/{cardId}")]
    public async Task<IActionResult> DeactivateCard(Guid cardId)
    {
        try
        {
            var result = await _cardService.DeactivateCard(cardId);
            return Ok(new { CardId = cardId, Status = result ? "Deactivated" : "Failed" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deactivating card");
            return StatusCode(500, new { error = "Card deactivation failed" });
        }
    }
}
