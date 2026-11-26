using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class IdentityController : ControllerBase
{
    private readonly ILogger<IdentityController> _logger;
    private readonly IIdentityManagementService _identityService;
    private readonly LICKValidationService _lickValidation;

    public IdentityController(
        ILogger<IdentityController> logger,
        IIdentityManagementService identityService,
        LICKValidationService lickValidation)
    {
        _logger = logger;
        _identityService = identityService;
        _lickValidation = lickValidation;
    }

    /// <summary>
    /// Create User.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("users")]
    public async Task<IActionResult> CreateUser([FromBody] CreateUserRequest request)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.CreatedBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var user = await _identityService.CreateUser(request.Username, request.Email, request.Roles);
            return Ok(new { UserId = user.Id, Username = user.Username, Roles = user.Roles });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating user");
            return StatusCode(500, new { error = "User creation failed" });
        }
    }

    /// <summary>
    /// Grant Permission.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("permissions/grant")]
    public async Task<IActionResult> GrantPermission([FromBody] GrantPermissionRequest request)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.GrantedBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var success = await _identityService.GrantPermission(request.Role, request.Resource, request.Action);
            return Ok(new { Success = success });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error granting permission");
            return StatusCode(500, new { error = "Permission grant failed" });
        }
    }

    /// <summary>
    /// Revoke Permission.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("permissions/revoke")]
    public async Task<IActionResult> RevokePermission([FromBody] RevokePermissionRequest request)
    {
        try
        {
            var isValidSignature = await _lickValidation.ValidateSignatureAsync(request.Signature, request.RevokedBy);
            if (!isValidSignature)
            {
                return BadRequest(new { error = "Invalid LICK signature" });
            }

            var success = await _identityService.RevokePermission(request.Role, request.Resource, request.Action);
            return Ok(new { Success = success });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error revoking permission");
            return StatusCode(500, new { error = "Permission revocation failed" });
        }
    }

    /// <summary>
    /// Get Permissions For Role.
    /// </summary>
    /// <param name="role">The role parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("permissions/{role}")]
    public async Task<IActionResult> GetPermissionsForRole(string role)
    {
        try
        {
            var permissions = await _identityService.GetPermissionsForRole(role);
            return Ok(new { Role = role, Permissions = permissions });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving permissions for role {Role}", role);
            return StatusCode(500, new { error = "Failed to retrieve permissions" });
        }
    }

    /// <summary>
    /// Validate User Permission.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("validate")]
    public async Task<IActionResult> ValidateUserPermission([FromBody] ValidatePermissionRequest request)
    {
        try
        {
            var hasPermission = await _identityService.ValidateUserPermission(request.UserId, request.Resource, request.Action);
            return Ok(new { HasPermission = hasPermission });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating user permission");
            return StatusCode(500, new { error = "Permission validation failed" });
        }
    }
}

public class CreateUserRequest
{
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public List<string> Roles { get; set; } = new();
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid CreatedBy { get; set; }
}

public class GrantPermissionRequest
{
    public string Role { get; set; } = string.Empty;
    public string Resource { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid GrantedBy { get; set; }
}

public class RevokePermissionRequest
{
    public string Role { get; set; } = string.Empty;
    public string Resource { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    public Guid RevokedBy { get; set; }
}

public class ValidatePermissionRequest
{
    public Guid UserId { get; set; }
    public string Resource { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
}
