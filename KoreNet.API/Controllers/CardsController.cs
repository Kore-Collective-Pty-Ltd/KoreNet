using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class CardsController : ControllerBase
    {
        [HttpPost("production-mode")]
        public async Task<IActionResult> MoveToProductionMode([FromBody] CardProductionRequest request)
        {
            return Ok(new
            {
                success = true,
                cardId = request.CardId,
                previousMode = "test",
                currentMode = "production",
                movedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/reload")]
        public async Task<IActionResult> ReloadCard(string cardId, [FromBody] CardReloadRequest request)
        {
            return Ok(new
            {
                success = true,
                cardId,
                amount = request.Amount,
                currency = request.Currency,
                newBalance = request.Amount,
                reloadedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/release")]
        public async Task<IActionResult> ReleaseCard(string cardId)
        {
            return Ok(new
            {
                success = true,
                cardId,
                status = "RELEASED",
                releasedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/pair")]
        public async Task<IActionResult> PairCard(string cardId, [FromBody] CardPairRequest request)
        {
            return Ok(new
            {
                success = true,
                cardId,
                pairedTo = request.PairTarget,
                pairType = request.PairType ?? "vault",
                pairedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/sync")]
        public async Task<IActionResult> SyncCard(string cardId)
        {
            return Ok(new
            {
                success = true,
                cardId,
                synced = true,
                lastTransaction = DateTime.UtcNow.ToString("O"),
                syncedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/initialize")]
        public async Task<IActionResult> InitializeCard(string cardId, [FromBody] CardInitRequest request)
        {
            return Ok(new
            {
                success = true,
                cardId,
                features = new
                {
                    contactless = request.EnableContactless,
                    online = request.EnableOnline,
                    international = request.EnableInternational,
                    atm = request.EnableAtm,
                    recurring = request.EnableRecurring
                },
                status = "INITIALIZED",
                initializedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("{cardId}")]
        public async Task<IActionResult> GetCard(string cardId)
        {
            return Ok(new
            {
                success = true,
                cardId,
                status = "ACTIVE",
                mode = "production",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("{cardId}/transactions")]
        public async Task<IActionResult> GetCardTransactions(string cardId, [FromQuery] int limit = 50)
        {
            return Ok(new
            {
                success = true,
                cardId,
                transactions = Array.Empty<object>(),
                totalCount = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/block")]
        public async Task<IActionResult> BlockCard(string cardId, [FromBody] CardBlockRequest request)
        {
            return Ok(new
            {
                success = true,
                cardId,
                status = "BLOCKED",
                reason = request.Reason,
                blockedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("{cardId}/unblock")]
        public async Task<IActionResult> UnblockCard(string cardId)
        {
            return Ok(new
            {
                success = true,
                cardId,
                status = "ACTIVE",
                unblockedAt = DateTime.UtcNow.ToString("O")
            });
        }
    }

    public class CardProductionRequest
    {
        public string CardId { get; set; } = string.Empty;
    }

    public class CardReloadRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
    }

    public class CardPairRequest
    {
        public string PairTarget { get; set; } = string.Empty;
        public string? PairType { get; set; }
    }

    public class CardInitRequest
    {
        public bool EnableContactless { get; set; } = true;
        public bool EnableOnline { get; set; } = true;
        public bool EnableInternational { get; set; } = true;
        public bool EnableAtm { get; set; } = true;
        public bool EnableRecurring { get; set; } = true;
    }

    public class CardBlockRequest
    {
        public string Reason { get; set; } = string.Empty;
    }
}
