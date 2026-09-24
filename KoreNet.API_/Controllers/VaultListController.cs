using Fabric.Data.Data;
using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/vaults")]
    public class VaultListController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<VaultListController> _logger;

        public VaultListController(FabricDbContext db, ILogger<VaultListController> logger)
        {
            _db = db;
            _logger = logger;
        }
        [HttpGet]
        [AllowAnonymous]
        [ProducesResponseType(typeof(VaultListResponse), 200)]
        public async Task<IActionResult> ListVaults(
            [FromQuery] string? currency = null,
            [FromQuery] string? owner = null,
            [FromQuery] string? type = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100)
        {
            try
            {
                if (page < 1) page = 1;
                if (pageSize < 1) pageSize = 1;
                if (pageSize > 1000) pageSize = 1000;

                var query = _db.Vaults.AsNoTracking().AsQueryable();

                if (!string.IsNullOrWhiteSpace(currency))
                    query = query.Where(v => v.Currency.ToLower() == currency.ToLower());

                if (!string.IsNullOrWhiteSpace(owner))
                    query = query.Where(v => v.OwnerId.ToLower().Contains(owner.ToLower()));

                if (!string.IsNullOrWhiteSpace(type))
                    query = query.Where(v => v.VaultName.ToLower().Contains(type.ToLower()));

                var totalCount = await query.CountAsync();

                // Captured local so the provider parameterises it; a NULL array column
                // would otherwise fail materialisation and take the whole list down.
                var noneIssued = Array.Empty<string>();

                var vaults = await query
                    .OrderBy(v => v.Id)
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .Select(v => new VaultSummary
                    {
                        VaultId = v.Id,
                        VaultName = v.VaultName,
                        Balance = v.Balance,
                        Currency = v.Currency,
                        Owner = v.OwnerId,
                        IssuedCards = v.IssuedCards ?? noneIssued,
                        PairedWallets = v.PairedWallets ?? noneIssued,
                        CreatedAt = v.CreatedAt
                    })
                    .ToListAsync();

                return Ok(new VaultListResponse
                {
                    TotalCount = totalCount,
                    Page = page,
                    PageSize = pageSize,
                    Vaults = vaults
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list vaults");
                return StatusCode(500, new { error = "Failed to retrieve vault list", detail = ex.Message });
            }
        }


    }

    public class VaultListResponse
    {
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
        public List<VaultSummary> Vaults { get; set; } = new();
    }
}
