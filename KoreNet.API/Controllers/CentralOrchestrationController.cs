using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/central-orchestration")]
    public class CentralOrchestrationController : ControllerBase
    {
        private readonly IOrchestrationService _service;
        private readonly ILogger<CentralOrchestrationController> _logger;

        public CentralOrchestrationController(IOrchestrationService service, ILogger<CentralOrchestrationController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("workflows")]
        public async Task<IActionResult> StartWorkflow([FromBody] StartWorkflowRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var evt = await _service.StartWorkflowAsync(request.TenantId, request.WorkflowType, request.StepName, request.Input);
            return Ok(new { success = true, eventId = evt.EventId, workflowId = evt.WorkflowId, status = evt.Status });
        }

        [HttpPost("workflows/{eventId}/complete")]
        public async Task<IActionResult> CompleteStep(string eventId, [FromBody] CompleteStepRequest request)
        {
            var evt = await _service.CompleteStepAsync(eventId, request.Output);
            return Ok(new { success = true, eventId = evt.EventId, status = evt.Status });
        }

        [HttpPost("workflows/{eventId}/fail")]
        public async Task<IActionResult> FailStep(string eventId, [FromBody] FailStepRequest request)
        {
            var evt = await _service.FailStepAsync(eventId, request.ErrorMessage);
            return Ok(new { success = true, eventId = evt.EventId, status = evt.Status, retryCount = evt.RetryCount });
        }

        [HttpGet("workflows/{workflowId}/events")]
        public async Task<IActionResult> GetWorkflowEvents(string workflowId)
        {
            var events = await _service.GetWorkflowEventsAsync(workflowId);
            return Ok(new { events, totalCount = events.Length });
        }

        [HttpGet("active")]
        public async Task<IActionResult> GetActiveWorkflows([FromQuery] string tenantId)
        {
            var events = await _service.GetActiveWorkflowsAsync(tenantId);
            return Ok(new { events, totalCount = events.Length });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetOrchestrationDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}
