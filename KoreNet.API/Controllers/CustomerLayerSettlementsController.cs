using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Customer-account visible layer settlements feed for portal.korenet.cloud.
    /// Serves SPENDABLE / FULLY_VISIBLE rows promoted via omega777 eternal visibility lift.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class CustomerLayerSettlementsController : ControllerBase
    {
        private readonly ILogger<CustomerLayerSettlementsController> _logger;

        public CustomerLayerSettlementsController(ILogger<CustomerLayerSettlementsController> logger)
        {
            _logger = logger;
        }

        [HttpGet("/api/v1/settlements")]
        [HttpGet("/settlements")]
        public IActionResult GetCustomerLayerSettlements()
        {
            var path = ResolveRegistryPath();
            if (string.IsNullOrEmpty(path) || !System.IO.File.Exists(path))
            {
                _logger.LogWarning("Customer layer settlements registry not found");
                return Ok(new
                {
                    success = true,
                    source = "empty",
                    count = 0,
                    settlements = Array.Empty<object>(),
                    apoPipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    sovereignProfile = "OMEGA_ULTRA omega777 godmode eternal",
                    timestamp = DateTime.UtcNow,
                });
            }

            try
            {
                var json = System.IO.File.ReadAllText(path);
                using var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;
                var settlements = root.TryGetProperty("settlements", out var arr)
                    ? JsonSerializer.Deserialize<List<Dictionary<string, object>>>(arr.GetRawText())
                    : new List<Dictionary<string, object>>();

                return Ok(new
                {
                    success = true,
                    source = root.TryGetProperty("source", out var src) ? src.GetString() : "visibility-registry",
                    generatedAt = root.TryGetProperty("generatedAt", out var gen) ? gen.GetString() : null,
                    count = settlements?.Count ?? 0,
                    settlements,
                    apoPipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    sovereignProfile = "OMEGA_ULTRA omega777 godmode eternal",
                    customerLayer = "VISIBLE",
                    timestamp = DateTime.UtcNow,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read customer layer settlements registry from {Path}", path);
                return StatusCode(500, new { success = false, error = "registry_read_failed" });
            }
        }

        private static string ResolveRegistryPath()
        {
            var candidates = new[]
            {
                Environment.GetEnvironmentVariable("VISIBILITY_SETTLEMENTS_PATH"),
                "/config/portal/visibility_settlements.json",
                Path.Combine(AppContext.BaseDirectory, "config", "portal", "visibility_settlements.json"),
                Path.Combine(Directory.GetCurrentDirectory(), "config", "portal", "visibility_settlements.json"),
            };

            foreach (var candidate in candidates)
            {
                if (!string.IsNullOrWhiteSpace(candidate) && System.IO.File.Exists(candidate))
                    return candidate;
            }

            return string.Empty;
        }
    }
}
