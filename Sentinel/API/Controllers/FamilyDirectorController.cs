using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class FamilyDirectorController : ControllerBase
{
    private readonly ILogger<FamilyDirectorController> _logger;
    private readonly IFamilyDirectorMonitoringService _familyDirectorService;

    public FamilyDirectorController(
        ILogger<FamilyDirectorController> logger,
        IFamilyDirectorMonitoringService familyDirectorService)
    {
        _logger = logger;
        _familyDirectorService = familyDirectorService;
    }

    /// <summary>
    /// Get All Entities.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet]
    public async Task<IActionResult> GetAllEntities()
    {
        try
        {
            var entities = await _familyDirectorService.GetAllEntities();
            return Ok(entities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving family/director entities");
            return StatusCode(500, new { error = "Failed to retrieve entities", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Suspicious Entities.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("suspicious")]
    public async Task<IActionResult> GetSuspiciousEntities()
    {
        try
        {
            var entities = await _familyDirectorService.GetSuspiciousEntities();
            return Ok(entities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving suspicious entities");
            return StatusCode(500, new { error = "Failed to retrieve suspicious entities", details = ex.Message });
        }
    }

    /// <summary>
    /// Add Entity.
    /// </summary>
    /// <param name="entity">The entity parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost]
    public async Task<IActionResult> AddEntity([FromBody] FamilyDirectorEntity entity)
    {
        try
        {
            var result = await _familyDirectorService.AddEntity(entity);
            return CreatedAtAction(nameof(GetAllEntities), new { id = result.Id }, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error adding family/director entity");
            return StatusCode(500, new { error = "Failed to add entity", details = ex.Message });
        }
    }

    /// <summary>
    /// Update Entity.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="entity">The entity parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPut("{id}")]
    public async Task<IActionResult> UpdateEntity(Guid id, [FromBody] FamilyDirectorEntity entity)
    {
        try
        {
            entity.Id = id;
            var result = await _familyDirectorService.UpdateEntity(entity);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating family/director entity");
            return StatusCode(500, new { error = "Failed to update entity", details = ex.Message });
        }
    }

    /// <summary>
    /// Delete Entity.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("{id}")]
    public async Task<IActionResult> DeleteEntity(Guid id)
    {
        try
        {
            var success = await _familyDirectorService.DeleteEntity(id);
            if (!success)
                return NotFound(new { error = "Entity not found" });

            return NoContent();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deleting family/director entity");
            return StatusCode(500, new { error = "Failed to delete entity", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Suspicious Activities.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id}/activities")]
    public async Task<IActionResult> GetSuspiciousActivities(Guid id)
    {
        try
        {
            var activities = await _familyDirectorService.GetSuspiciousActivities(id);
            return Ok(activities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving suspicious activities");
            return StatusCode(500, new { error = "Failed to retrieve activities", details = ex.Message });
        }
    }

    /// <summary>
    /// Mark As Suspicious.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id}/mark-suspicious")]
    public async Task<IActionResult> MarkAsSuspicious(Guid id, [FromBody] MarkSuspiciousRequest request)
    {
        try
        {
            var success = await _familyDirectorService.MarkAsSuspicious(id, request.Reason);
            if (!success)
                return NotFound(new { error = "Entity not found" });

            return Ok(new { message = "Entity marked as suspicious" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error marking entity as suspicious");
            return StatusCode(500, new { error = "Failed to mark as suspicious", details = ex.Message });
        }
    }

    /// <summary>
    /// Clear Suspicious Flag.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id}/clear-suspicious")]
    public async Task<IActionResult> ClearSuspiciousFlag(Guid id)
    {
        try
        {
            var success = await _familyDirectorService.ClearSuspiciousFlag(id);
            if (!success)
                return NotFound(new { error = "Entity not found" });

            return Ok(new { message = "Suspicious flag cleared" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error clearing suspicious flag");
            return StatusCode(500, new { error = "Failed to clear suspicious flag", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Remediation Options.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id}/remediation-options")]
    public async Task<IActionResult> GetRemediationOptions(Guid id)
    {
        try
        {
            var options = await _familyDirectorService.GetRemediationOptions(id);
            return Ok(options);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving remediation options");
            return StatusCode(500, new { error = "Failed to retrieve remediation options", details = ex.Message });
        }
    }

    /// <summary>
    /// Execute Remediation.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{id}/execute-remediation")]
    public async Task<IActionResult> ExecuteRemediation(Guid id, [FromBody] ExecuteRemediationRequest request)
    {
        try
        {
            var success = await _familyDirectorService.ExecuteRemediation(id, request.ActionType);
            if (!success)
                return NotFound(new { error = "Entity not found" });

            return Ok(new { message = "Remediation action executed successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing remediation action");
            return StatusCode(500, new { error = "Failed to execute remediation", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Dashboard.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("dashboard")]
    public async Task<IActionResult> GetDashboard()
    {
        try
        {
            var entities = await _familyDirectorService.GetAllEntities();
            var suspicious = await _familyDirectorService.GetSuspiciousEntities();
            return Ok(new { entities, suspicious, totalCount = entities.Count, suspiciousCount = suspicious.Count });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving family director dashboard");
            return StatusCode(500, new { error = "Failed to retrieve dashboard", details = ex.Message });
        }
    }
}

public class MarkSuspiciousRequest
{
    public string Reason { get; set; } = string.Empty;
}

public class ExecuteRemediationRequest
{
    public string ActionType { get; set; } = string.Empty;
}
