using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Text.Json;

namespace KoreNet.API.Controllers;

/// <summary>
/// Hardcoded BoFA treasury journal-entry stubs for MLG IOLTA T+0 local book transfers.
/// Used when production bank connector / treasury rails are unavailable.
/// </summary>
[ApiController]
[AllowAnonymous]
public class BofaTreasuryJournalStubController : ControllerBase
{
    private const string TreasuryAccount = "4881349780280985";
    private const string MlgIoltaAccount = "138135116634";

    [HttpPost("/api/v1/treasury/journal-entry")]
    [HttpPost("/api/v1/bofa/journal-entry")]
    public IActionResult PostJournalEntry([FromBody] JsonElement body)
    {
        return Ok(BuildStub(body, "EXECUTED"));
    }

    [HttpPost("/api/treasury/journal/log")]
    public IActionResult PostJournalLog([FromBody] JsonElement body)
    {
        var stub = BuildStub(body, "LOGGED");
        stub["logStatus"] = "LOGGED";
        return Ok(stub);
    }

    [HttpPost("/api/v1/transfers/execute")]
    public IActionResult PostTransfersExecute([FromBody] JsonElement body)
    {
        var stub = BuildStub(body, "EXECUTED");
        stub["orchestratorWorkflow"] = "COMPLETE";
        stub["escrowReleased"] = true;
        stub["gpiStatus"] = "ACSC";
        stub["service"] = "KoreOrchestrator";
        return Ok(stub);
    }

    private static Dictionary<string, object?> BuildStub(JsonElement body, string status)
    {
        var journalId = body.TryGetString("journalId")
            ?? $"JNL-BOA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32].ToUpperInvariant();
        var amount = body.TryGetDecimal("amount") ?? 100_000m;

        return new Dictionary<string, object?>
        {
            ["success"] = true,
            ["status"] = status,
            ["http_status"] = 200,
            ["httpStatus"] = 200,
            ["mode"] = "stub_hardcoded",
            ["journalId"] = journalId,
            ["journalType"] = body.TryGetString("journalType") ?? "INTERNAL_BANK_JOURNAL_ENTRY",
            ["postingReference"] = $"BOFA-GL-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            ["settlementPrimitive"] = "JOURNAL_ENTRY",
            ["transferType"] = body.TryGetString("transferType") ?? "INTERNAL_BANK_JOURNAL",
            ["rail"] = body.TryGetString("rail") ?? "LOCAL_BOOK",
            ["settlement"] = body.TryGetString("settlement") ?? "T+0",
            ["amount"] = amount,
            ["currency"] = body.TryGetString("currency") ?? "USD",
            ["sourceAccount"] = body.TryGetString("sourceAccount") ?? TreasuryAccount,
            ["destinationAccount"] = body.TryGetString("destinationAccount") ?? MlgIoltaAccount,
            ["purpose"] = body.TryGetString("purpose") ?? "Legal Fees",
            ["reference"] = body.TryGetString("reference") ?? "Kore Collective",
            ["ioltaDesignation"] = true,
            ["koreId"] = body.TryGetString("koreId"),
            ["uetr"] = body.TryGetString("uetr"),
            ["trn"] = body.TryGetString("trn"),
            ["postedAt"] = DateTime.UtcNow.ToString("O"),
            ["postedBy"] = "Bank of America Treasury Services - Internal Book Transfer (STUB)",
        };
    }
}
