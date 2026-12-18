using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using System.Text.Json;

namespace SentinelWebApi.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public class GIRCController : ControllerBase
    {
        private readonly IGIRCGovernanceService _gircService;
        private readonly ILogger<GIRCController> _logger;

        public GIRCController(IGIRCGovernanceService gircService, ILogger<GIRCController> logger)
        {
            _gircService = gircService;
            _logger = logger;
        }

        /// <summary>
        /// Initialize Framework.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("initialize")]
        public async Task<IActionResult> InitializeFramework()
        {
            try
            {
                var result = await _gircService.InitializeGIRCFramework();
                return Ok(new { success = result, message = "GIRC Framework initialization completed" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize GIRC Framework");
                return StatusCode(500, new { error = "Failed to initialize GIRC Framework" });
            }
        }

        /// <summary>
        /// Validate Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-compliance")]
        public async Task<IActionResult> ValidateCompliance([FromBody] GovernanceValidationRequest request)
        {
            try
            {
                var result = await _gircService.ValidateGovernanceCompliance(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate governance compliance");
                return StatusCode(500, new { error = "Failed to validate governance compliance" });
            }
        }

        /// <summary>
        /// Get Active Proposals.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("proposals")]
        public async Task<IActionResult> GetActiveProposals()
        {
            try
            {
                var proposals = await _gircService.GetActiveProposals();
                return Ok(proposals);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get active proposals");
                return StatusCode(500, new { error = "Failed to get active proposals" });
            }
        }

        /// <summary>
        /// Submit Proposal.
        /// </summary>
        /// <param name="proposal">The proposal parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("proposals")]
        public async Task<IActionResult> SubmitProposal([FromBody] GovernanceProposal proposal)
        {
            try
            {
                var result = await _gircService.SubmitGovernanceProposal(proposal);
                return Ok(new { success = result, proposalId = proposal.ProposalId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to submit governance proposal");
                return StatusCode(500, new { error = "Failed to submit governance proposal" });
            }
        }

        /// <summary>
        /// Process Vote.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("vote")]
        public async Task<IActionResult> ProcessVote([FromBody] VotingRequest request)
        {
            try
            {
                var result = await _gircService.ProcessVote(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process vote");
                return StatusCode(500, new { error = "Failed to process vote" });
            }
        }

        /// <summary>
        /// Generate Compliance Report.
        /// </summary>
        /// <param name="jurisdiction">The jurisdiction parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("compliance-report/{jurisdiction}")]
        public async Task<IActionResult> GenerateComplianceReport(string jurisdiction)
        {
            try
            {
                var report = await _gircService.GenerateComplianceReport(jurisdiction);
                return Ok(report);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate compliance report for {Jurisdiction}", jurisdiction);
                return StatusCode(500, new { error = "Failed to generate compliance report" });
            }
        }
    }
}
