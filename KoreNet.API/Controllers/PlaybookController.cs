using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/playbook")]
    public class PlaybookController : ControllerBase
    {
        private readonly IPlaybookService _playbookService;
        private readonly ILogger<PlaybookController> _logger;

        public PlaybookController(IPlaybookService playbookService, ILogger<PlaybookController> logger)
        {
            _playbookService = playbookService;
            _logger = logger;
        }

        [HttpGet]
        public async Task<IActionResult> ListPlaybooks()
        {
            var docs = await _playbookService.ListPlaybooksAsync();
            return Ok(new { documents = docs, count = docs.Length });
        }

        [HttpGet("{slug}")]
        public async Task<IActionResult> GetPlaybook(string slug)
        {
            var doc = await _playbookService.GetPlaybookAsync(slug);
            if (doc.Status == "not_found")
                return NotFound(new { message = $"Playbook '{slug}' not found" });

            return Ok(doc);
        }

        [HttpGet("{slug}/versions")]
        public async Task<IActionResult> GetVersionHistory(string slug)
        {
            var versions = await _playbookService.GetVersionHistoryAsync(slug);
            return Ok(new { slug, versions, count = versions.Length });
        }

        [HttpGet("search")]
        public async Task<IActionResult> Search([FromQuery] string q)
        {
            if (string.IsNullOrWhiteSpace(q))
                return BadRequest(new { message = "Query parameter 'q' is required" });

            var results = await _playbookService.SearchAsync(q);
            return Ok(new { query = q, results, count = results.Length });
        }

        [HttpPost("sync")]
        public async Task<IActionResult> SyncFromSystem()
        {
            _logger.LogInformation("Triggering playbook sync from system metadata");
            var result = await _playbookService.SyncFromSystemAsync();
            return Ok(result);
        }

        [HttpGet("{slug}/audit")]
        public async Task<IActionResult> GetAuditLog(string slug, [FromQuery] int limit = 50)
        {
            var entries = await _playbookService.GetAuditLogAsync(slug, limit);
            return Ok(new { slug, entries, count = entries.Length });
        }
    }
}
