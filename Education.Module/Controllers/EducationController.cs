using Microsoft.AspNetCore.Mvc;
using Education.Module.Models;
using Education.Module.Services;

namespace Education.Module.Controllers;

[ApiController]
[Route("education")]
[Produces("application/json")]
public sealed class EducationController : ControllerBase
{
    private readonly IEducationCredentialService _credentials;
    private readonly ILearningRecordService _records;
    private readonly IInstitutionService _institutions;
    private readonly ILogger<EducationController> _logger;

    public EducationController(
        IEducationCredentialService credentials,
        ILearningRecordService records,
        IInstitutionService institutions,
        ILogger<EducationController> logger)
    {
        _credentials = credentials;
        _records = records;
        _institutions = institutions;
        _logger = logger;
    }

    /// <summary>POST /education/credential/issue — Issue a sovereign education credential.</summary>
    [HttpPost("credential/issue")]
    [ProducesResponseType(typeof(EducationCredential), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> IssueCredential([FromBody] EducationCredential credential, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _credentials.IssueCredentialAsync(credential, ct);
        return CreatedAtAction(nameof(GetCredential), new { id = result.CredentialId }, result);
    }

    /// <summary>GET /education/credential/{id} — Get a credential by ID.</summary>
    [HttpGet("credential/{id}")]
    [ProducesResponseType(typeof(EducationCredential), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetCredential(string id, CancellationToken ct)
    {
        var result = await _credentials.GetCredentialAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /education/credential/{id}/token — Generate a verifiable credential token.</summary>
    [HttpPost("credential/{id}/token")]
    [ProducesResponseType(typeof(CredentialToken), 201)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GenerateToken(string id, CancellationToken ct)
    {
        try { return CreatedAtAction(nameof(GetCredential), new { id }, await _credentials.GenerateTokenAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "CREDENTIAL_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>GET /education/credential/student/{studentId} — Get credentials for a student.</summary>
    [HttpGet("credential/student/{studentId}")]
    [ProducesResponseType(typeof(IReadOnlyList<EducationCredential>), 200)]
    public async Task<IActionResult> GetCredentialsByStudent(string studentId, CancellationToken ct) =>
        Ok(await _credentials.GetByStudentAsync(studentId, ct));

    /// <summary>POST /education/record/enrol — Enrol a student.</summary>
    [HttpPost("record/enrol")]
    [ProducesResponseType(typeof(LearningRecord), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Enrol([FromBody] LearningRecord record, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _records.EnrolAsync(record, ct);
        return CreatedAtAction(nameof(GetRecord), new { id = result.RecordId }, result);
    }

    /// <summary>GET /education/record/{id} — Get a learning record.</summary>
    [HttpGet("record/{id}")]
    [ProducesResponseType(typeof(LearningRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetRecord(string id, CancellationToken ct)
    {
        var result = await _records.GetRecordAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /education/record/student/{studentId} — Get learning records for a student.</summary>
    [HttpGet("record/student/{studentId}")]
    [ProducesResponseType(typeof(IReadOnlyList<LearningRecord>), 200)]
    public async Task<IActionResult> GetByStudent(string studentId, CancellationToken ct) =>
        Ok(await _records.GetByStudentAsync(studentId, ct));

    /// <summary>POST /education/record/{id}/graduate — Graduate a student.</summary>
    [HttpPost("record/{id}/graduate")]
    [ProducesResponseType(typeof(LearningRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> Graduate(string id, CancellationToken ct)
    {
        try { return Ok(await _records.GraduateAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "RECORD_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>POST /education/institution — Register an institution.</summary>
    [HttpPost("institution")]
    [ProducesResponseType(typeof(EducationInstitution), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RegisterInstitution([FromBody] EducationInstitution institution, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _institutions.RegisterAsync(institution, ct);
        return CreatedAtAction(nameof(GetInstitution), new { id = result.InstitutionId }, result);
    }

    /// <summary>GET /education/institution/{id} — Get an institution.</summary>
    [HttpGet("institution/{id}")]
    [ProducesResponseType(typeof(EducationInstitution), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetInstitution(string id, CancellationToken ct)
    {
        var result = await _institutions.GetInstitutionAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Education" });
}
