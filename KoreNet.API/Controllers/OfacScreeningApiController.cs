using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Compliance;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/compliance/ofac")]
    [Authorize]
    public class OfacScreeningApiController : ControllerBase
    {
        private readonly ILogger<OfacScreeningApiController> _logger;
        private readonly IComplianceGatewayService _complianceGateway;

        public OfacScreeningApiController(
            ILogger<OfacScreeningApiController> logger,
            IComplianceGatewayService complianceGateway)
        {
            _logger = logger;
            _complianceGateway = complianceGateway;
        }

        [HttpPost("exact-match")]
        [AllowAnonymous]
        public async Task<IActionResult> ExactMatch([FromBody] OfacEntityRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("OFAC exact match screening for entity: {EntityName}, type: {EntityType}, country: {Country}",
                request?.EntityName, request?.EntityType, request?.Country);

            try
            {
                var complianceRequest = new FullComplianceRequest
                {
                    EntityName = request?.EntityName ?? string.Empty,
                    EntityType = request?.EntityType ?? "INDIVIDUAL",
                    CountryCode = request?.Country ?? string.Empty,
                    TransactionType = "OFAC_EXACT_MATCH"
                };

                var result = await _complianceGateway.RunFullComplianceCheckAsync(complianceRequest, ct);
                var ofacCheck = result.OfacSanctionsCheck;

                var exactMatchResult = new ExactMatchResult
                {
                    IsMatch = ofacCheck != null && !ofacCheck.IsPassed,
                    MatchedName = ofacCheck != null && !ofacCheck.IsPassed ? (request?.EntityName ?? string.Empty) : string.Empty,
                    ListType = ofacCheck != null && !ofacCheck.IsPassed ? "SDN" : string.Empty
                };

                return Ok(exactMatchResult);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OFAC exact match screening failed for entity: {EntityName}", request?.EntityName);
                return StatusCode(500, new { error = $"OFAC exact match screening failed: {ex.Message}" });
            }
        }

        [HttpPost("fuzzy-match")]
        [AllowAnonymous]
        public async Task<IActionResult> FuzzyMatch([FromBody] OfacFuzzyMatchRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("OFAC fuzzy match screening for entity: {EntityName}, threshold: {Threshold}",
                request?.EntityName, request?.Threshold);

            try
            {
                var complianceRequest = new FullComplianceRequest
                {
                    EntityName = request?.EntityName ?? string.Empty,
                    EntityType = request?.EntityType ?? "INDIVIDUAL",
                    CountryCode = request?.Country ?? string.Empty,
                    TransactionType = "OFAC_FUZZY_MATCH"
                };

                var result = await _complianceGateway.RunFullComplianceCheckAsync(complianceRequest, ct);
                var ofacCheck = result.OfacSanctionsCheck;

                var fuzzyResults = new List<FuzzyMatchResult>();

                if (ofacCheck != null && !ofacCheck.IsPassed)
                {
                    fuzzyResults.Add(new FuzzyMatchResult
                    {
                        MatchedName = request?.EntityName ?? string.Empty,
                        ConfidenceScore = 0.85,
                        ListType = "SDN"
                    });
                }

                return Ok(fuzzyResults);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OFAC fuzzy match screening failed for entity: {EntityName}", request?.EntityName);
                return StatusCode(500, new { error = $"OFAC fuzzy match screening failed: {ex.Message}" });
            }
        }

        [HttpPost("alias-match")]
        [AllowAnonymous]
        public async Task<IActionResult> AliasMatch([FromBody] OfacEntityRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("OFAC alias match screening for entity: {EntityName}", request?.EntityName);

            try
            {
                var complianceRequest = new FullComplianceRequest
                {
                    EntityName = request?.EntityName ?? string.Empty,
                    EntityType = request?.EntityType ?? "INDIVIDUAL",
                    CountryCode = request?.Country ?? string.Empty,
                    TransactionType = "OFAC_ALIAS_MATCH"
                };

                var result = await _complianceGateway.RunFullComplianceCheckAsync(complianceRequest, ct);
                var ofacCheck = result.OfacSanctionsCheck;

                var aliasResults = new List<AliasMatchResult>();

                if (ofacCheck != null && !ofacCheck.IsPassed)
                {
                    aliasResults.Add(new AliasMatchResult
                    {
                        MatchedAlias = request?.EntityName ?? string.Empty,
                        ConfidenceScore = 0.80,
                        ListType = "SDN"
                    });
                }

                return Ok(aliasResults);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OFAC alias match screening failed for entity: {EntityName}", request?.EntityName);
                return StatusCode(500, new { error = $"OFAC alias match screening failed: {ex.Message}" });
            }
        }
    }

    public class OfacEntityRequest
    {
        public string? EntityName { get; set; }
        public string? EntityType { get; set; }
        public string? Country { get; set; }
    }

    public class OfacFuzzyMatchRequest
    {
        public string? EntityName { get; set; }
        public string? EntityType { get; set; }
        public string? Country { get; set; }
        public double Threshold { get; set; } = 0.8;
    }
}
