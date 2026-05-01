using KoreCRM.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreCRM.Module.Controllers;

/// <summary>
/// KoreCRM REST API controller for contact, beneficiary, and relationship management.
/// </summary>
[ApiController]
[Route("api/v1/crm")]
public class CRMController : ControllerBase
{
    private readonly IKoreCRMService _crm;
    private readonly ILogger<CRMController> _logger;

    public CRMController(IKoreCRMService crm, ILogger<CRMController> logger)
    {
        _crm = crm;
        _logger = logger;
    }

    /// <summary>CRM module dashboard.</summary>
    [HttpGet("dashboard")]
    public async Task<IActionResult> Dashboard() => Ok(await _crm.GetDashboardAsync());

    /// <summary>Create a new contact.</summary>
    [HttpPost("contacts")]
    public async Task<IActionResult> CreateContact([FromBody] CreateContactDto dto)
    {
        var result = await _crm.CreateContactAsync(dto);
        return Created($"/api/v1/crm/contacts/{result.ContactId}", result);
    }

    /// <summary>Get contact by ID.</summary>
    [HttpGet("contacts/{contactId}")]
    public async Task<IActionResult> GetContact(string contactId)
    {
        var result = await _crm.GetContactAsync(contactId);
        return result == null ? NotFound() : Ok(result);
    }

    /// <summary>Update contact.</summary>
    [HttpPut("contacts/{contactId}")]
    public async Task<IActionResult> UpdateContact(string contactId, [FromBody] UpdateContactDto dto)
    {
        var result = await _crm.UpdateContactAsync(contactId, dto);
        return Ok(result);
    }

    /// <summary>Archive a contact (soft delete).</summary>
    [HttpDelete("contacts/{contactId}")]
    public async Task<IActionResult> DeleteContact(string contactId, [FromQuery] bool permanent = false)
    {
        var result = await _crm.DeleteContactAsync(contactId, permanent);
        return Ok(result);
    }

    /// <summary>Search contacts.</summary>
    [HttpGet("contacts")]
    public async Task<IActionResult> SearchContacts([FromQuery] SearchContactsDto dto)
    {
        var results = await _crm.SearchContactsAsync(dto);
        return Ok(new { contacts = results, total = results.Count });
    }

    /// <summary>Full 360-degree contact view.</summary>
    [HttpGet("contacts/{contactId}/360")]
    public async Task<IActionResult> Contact360(string contactId)
    {
        var result = await _crm.GetContact360Async(contactId);
        return Ok(result);
    }

    /// <summary>Update KYC/compliance status.</summary>
    [HttpPut("contacts/{contactId}/kyc")]
    public async Task<IActionResult> UpdateKYC(string contactId, [FromBody] KYCUpdateDto dto)
    {
        var result = await _crm.UpdateKYCStatusAsync(contactId, dto);
        return Ok(result);
    }

    /// <summary>Run sanctions screening.</summary>
    [HttpPost("contacts/{contactId}/sanctions-screening")]
    public async Task<IActionResult> SanctionsScreening(string contactId)
    {
        var result = await _crm.RunSanctionsScreeningAsync(contactId);
        return Ok(result);
    }

    /// <summary>Link beneficiary to contact.</summary>
    [HttpPost("contacts/{contactId}/beneficiaries")]
    public async Task<IActionResult> LinkBeneficiary(string contactId, [FromBody] LinkBeneficiaryRequest req)
    {
        var result = await _crm.LinkBeneficiaryAsync(contactId, req.BeneficiaryId, req.IsPrimary);
        return Ok(result);
    }

    /// <summary>Unlink beneficiary.</summary>
    [HttpDelete("contacts/{contactId}/beneficiaries/{beneficiaryId}")]
    public async Task<IActionResult> UnlinkBeneficiary(string contactId, string beneficiaryId)
    {
        await _crm.UnlinkBeneficiaryAsync(contactId, beneficiaryId);
        return Ok(new { unlinked = true });
    }

    /// <summary>Get contact beneficiaries.</summary>
    [HttpGet("contacts/{contactId}/beneficiaries")]
    public async Task<IActionResult> GetBeneficiaries(string contactId)
    {
        var results = await _crm.GetContactBeneficiariesAsync(contactId);
        return Ok(new { beneficiaries = results });
    }

    /// <summary>Record interaction.</summary>
    [HttpPost("contacts/{contactId}/interactions")]
    public async Task<IActionResult> AddInteraction(string contactId, [FromBody] AddInteractionDto dto)
    {
        var result = await _crm.AddInteractionAsync(contactId, dto);
        return Ok(result);
    }

    /// <summary>Get interactions.</summary>
    [HttpGet("contacts/{contactId}/interactions")]
    public async Task<IActionResult> GetInteractions(string contactId, [FromQuery] string? interactionType = null, [FromQuery] int limit = 50)
    {
        var results = await _crm.GetInteractionsAsync(contactId, interactionType, limit);
        return Ok(new { interactions = results });
    }

    /// <summary>Add note.</summary>
    [HttpPost("contacts/{contactId}/notes")]
    public async Task<IActionResult> AddNote(string contactId, [FromBody] AddNoteDto dto)
    {
        var result = await _crm.AddNoteAsync(contactId, dto);
        return Ok(result);
    }

    /// <summary>Get notes.</summary>
    [HttpGet("contacts/{contactId}/notes")]
    public async Task<IActionResult> GetNotes(string contactId)
    {
        var results = await _crm.GetNotesAsync(contactId);
        return Ok(new { notes = results });
    }

    /// <summary>Add relationship.</summary>
    [HttpPost("contacts/{contactId}/relationships")]
    public async Task<IActionResult> AddRelationship(string contactId, [FromBody] AddRelationshipDto dto)
    {
        var bound = dto with { SourceContactId = contactId };
        var result = await _crm.AddRelationshipAsync(bound);
        return Ok(result);
    }

    /// <summary>Get relationships.</summary>
    [HttpGet("contacts/{contactId}/relationships")]
    public async Task<IActionResult> GetRelationships(string contactId, [FromQuery] string direction = "all")
    {
        var results = await _crm.GetRelationshipsAsync(contactId, direction);
        return Ok(new { relationships = results });
    }

    /// <summary>Record payment against contact.</summary>
    [HttpPost("contacts/{contactId}/payments")]
    public async Task<IActionResult> RecordPayment(string contactId, [FromBody] RecordPaymentDto dto)
    {
        var result = await _crm.RecordPaymentAsync(contactId, dto);
        return Ok(result);
    }

    /// <summary>Record settlement against contact.</summary>
    [HttpPost("contacts/{contactId}/settlements")]
    public async Task<IActionResult> RecordSettlement(string contactId, [FromBody] RecordSettlementDto dto)
    {
        var result = await _crm.RecordSettlementAsync(contactId, dto);
        return Ok(result);
    }
}

public record LinkBeneficiaryRequest(string BeneficiaryId, bool IsPrimary = false);
