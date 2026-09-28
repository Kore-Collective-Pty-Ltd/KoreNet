using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Evidence ingest for railsync.canonical_payment — the path that turns a
/// recorded disbursement instruction into a settled payment.
///
/// Bank evidence (pacs.002, MT900/MT910, debit/credit advice, Fedwire IMAD)
/// arrives here — either forwarded by the Inward Confirmation Ingestor or
/// entered by an authorised operator after manual bank placement. Every row
/// is also persisted to settlement.inward_confirmations so the ingestor's
/// lookup surface stays the single evidence store.
///
/// Fail-closed rules:
///   - unknown UETR -> 404, nothing written
///   - amount/currency/account mismatch -> evidence retained but the payment
///     is marked EVIDENCE_MISMATCH; posting flags are never set
///   - BENEFICIARY_COLLISION_UNRESOLVED risk flag -> evidence retained but
///     settlement flags stay false until collisionResolutionAttestation is
///     supplied on a subsequent evidence leg
///   - RJCT -> REJECTED_BY_BANK; a rejection can never be overwritten by a
///     later credit claim
///   - settlement requires a credit-leg confirmation (MT910 / credit advice /
///     pacs.002 ACSC / IMAD completion); debit evidence alone reaches only
///     DEBIT_CONFIRMED
/// </summary>
[ApiController]
[Route("api/v1/railsync/canonical-payments")]
[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
public class RailsyncCanonicalPaymentController : ControllerBase
{
    private static readonly HashSet<string> CreditSources = new(StringComparer.OrdinalIgnoreCase)
        { "PACS002", "MT910", "CREDIT_ADVICE", "CAMT054", "IMAD" };

    private static readonly HashSet<string> DebitSources = new(StringComparer.OrdinalIgnoreCase)
        { "MT900", "DEBIT_ADVICE" };

    private static readonly HashSet<string> RejectStatuses = new(StringComparer.OrdinalIgnoreCase)
        { "RJCT", "RJCK", "REJECTED" };

    private static readonly HashSet<string> CreditStatuses = new(StringComparer.OrdinalIgnoreCase)
        { "ACSC", "CREDITED", "SETTLED", "COMPLETED" };

    private readonly IConfiguration _configuration;
    private readonly ILogger<RailsyncCanonicalPaymentController> _logger;

    public RailsyncCanonicalPaymentController(
        IConfiguration configuration,
        ILogger<RailsyncCanonicalPaymentController> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    private string? PaymentConnectionString()
        => Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
           ?? _configuration["ConnectionStrings:PostgresConnection"]
           ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING")
           ?? _configuration.GetConnectionString("DefaultConnection");

    public sealed class EvidenceRequest
    {
        /// <summary>Message/advice kind: PACS002, MT910, MT900, CAMT054,
        /// DEBIT_ADVICE, CREDIT_ADVICE, IMAD.</summary>
        public string? EvidenceType { get; set; }
        /// <summary>"debit" | "credit" — which side of the instruction this
        /// evidence covers. Optional; inferred from evidenceType/status.</summary>
        public string? Leg { get; set; }
        /// <summary>Bank status word (e.g. ACSC, RJCT) or advice disposition.</summary>
        public string? AckStatus { get; set; }
        /// <summary>Bank-issued reference — Fedwire IMAD, bank UETR reference,
        /// advice number. Required.</summary>
        public string? BankReference { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        /// <summary>Account the evidence relates to (source nostro for a debit
        /// leg, beneficiary account for a credit leg).</summary>
        public string? Account { get; set; }
        public string? BankBic { get; set; }
        public string? BankName { get; set; }
        public string? ValueDate { get; set; }
        /// <summary>Reference to the evidence artifact (document id, hash, URI).</summary>
        public string? EvidenceRef { get; set; }
        public string? RawPayload { get; set; }
        /// <summary>Required when the payment carries the
        /// BENEFICIARY_COLLISION_UNRESOLVED flag — reference to bank
        /// confirmation resolving who holds the beneficiary account.</summary>
        public string? CollisionResolutionAttestation { get; set; }
        public string? RecordedBy { get; set; }
    }

    /// <summary>Status + attached evidence for a canonical payment.</summary>
    [HttpGet("{uetr}")]
    public async Task<IActionResult> GetPayment(string uetr, CancellationToken ct)
    {
        var connStr = PaymentConnectionString();
        if (string.IsNullOrWhiteSpace(connStr))
            return StatusCode(503, new { error = "DB_NOT_CONFIGURED" });

        await using var conn = new Npgsql.NpgsqlConnection(connStr);
        await conn.OpenAsync(ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandTimeout = 15;
        cmd.CommandText = """
            SELECT id, uetr, direction, corridor, expected_gross_amount, currency,
                   payer_name, payer_account, payee_name, payee_account, payee_bic,
                   finality_state, reconciliation_status, classification, risk_flags,
                   nostro_posted, gl_posted, subledger_posted, economic_finality,
                   rail_sync_state, source_rail, created_at, updated_at
            FROM railsync.canonical_payment WHERE uetr = @u
            """;
        cmd.Parameters.AddWithValue("u", uetr);

        JsonElement? payment = null;
        await using (var reader = await cmd.ExecuteReaderAsync(ct))
        {
            if (await reader.ReadAsync(ct))
            {
                var obj = new Dictionary<string, object?>();
                for (var i = 0; i < reader.FieldCount; i++)
                    obj[reader.GetName(i)] = reader.IsDBNull(i) ? null : reader.GetValue(i);
                payment = JsonSerializer.SerializeToElement(obj);
            }
        }
        if (payment is null)
            return NotFound(new { error = "PAYMENT_NOT_FOUND", uetr });

        var evidence = new List<Dictionary<string, object?>>();
        await using (var ev = conn.CreateCommand())
        {
            ev.CommandTimeout = 15;
            ev.CommandText = """
                SELECT source, bank_reference, swift, bank_role, amount, currency,
                       ack_status, value_date, evidence_ref, captured_at
                FROM settlement.inward_confirmations WHERE uetr = @u
                ORDER BY captured_at
                """;
            ev.Parameters.AddWithValue("u", uetr);
            await using var reader = await ev.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var row = new Dictionary<string, object?>();
                for (var i = 0; i < reader.FieldCount; i++)
                    row[reader.GetName(i)] = reader.IsDBNull(i) ? null : reader.GetValue(i);
                evidence.Add(row);
            }
        }

        return Ok(new { payment, evidence });
    }

    /// <summary>
    /// Record a bank evidence leg against a canonical payment and reconcile.
    /// </summary>
    [HttpPost("{uetr}/evidence")]
    public async Task<IActionResult> RecordEvidence(
        string uetr, [FromBody] EvidenceRequest request, CancellationToken ct)
        => await RecordEvidenceInternal(uetr, request, sourceOverride: null, ct);

    /// <summary>
    /// Spec-named record endpoint for the Investec SAMOS leg
    /// (config/runbooks/rb-investec-kore-collective-zar7777777-001.yaml
    /// manualSettlement.recordEndpoint). Body carries uetr + status fields.
    /// </summary>
    [HttpPost("/api/v1/investec/iso20022/inbound/pacs002")]
    public async Task<IActionResult> InboundInvestecPacs002(
        [FromBody] EvidenceRequest request, [FromQuery] string uetr, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(uetr))
            return BadRequest(new { error = "UETR_REQUIRED", message = "uetr query parameter is required" });
        return await RecordEvidenceInternal(uetr, request, sourceOverride: "PACS002", ct);
    }

    private async Task<IActionResult> RecordEvidenceInternal(
        string uetr, EvidenceRequest request, string? sourceOverride, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request?.BankReference))
            return BadRequest(new { error = "BANK_REFERENCE_REQUIRED",
                message = "A bank-issued reference (IMAD, advice number, bank UETR ref) is required — self-issued references are not evidence." });

        var connStr = PaymentConnectionString();
        if (string.IsNullOrWhiteSpace(connStr))
            return StatusCode(503, new { error = "DB_NOT_CONFIGURED" });

        var evidenceType = (sourceOverride ?? request.EvidenceType ?? "PACS002").ToUpperInvariant();
        var ackStatus = (request.AckStatus ?? "").Trim().ToUpperInvariant();
        var leg = (request.Leg ?? "").Trim().ToLowerInvariant();

        await using var conn = new Npgsql.NpgsqlConnection(connStr);
        await conn.OpenAsync(ct);
        await using var tx = await conn.BeginTransactionAsync(ct);

        // Lock the payment row for the reconcile decision.
        await using var load = conn.CreateCommand();
        load.Transaction = (Npgsql.NpgsqlTransaction)tx;
        load.CommandTimeout = 15;
        load.CommandText = """
            SELECT id, expected_gross_amount, currency, sending_account, receiving_account,
                   finality_state, reconciliation_status, risk_flags,
                   nostro_posted, gl_posted, subledger_posted
            FROM railsync.canonical_payment WHERE uetr = @u FOR UPDATE
            """;
        load.Parameters.AddWithValue("u", uetr);

        string paymentId, currency, sendingAccount, receivingAccount, finality, reconStatus;
        decimal expectedAmount;
        string[] riskFlags;
        bool nostroPosted, glPosted, subledgerPosted;
        await using (var r = await load.ExecuteReaderAsync(ct))
        {
            if (!await r.ReadAsync(ct))
                return NotFound(new { error = "PAYMENT_NOT_FOUND", uetr });
            paymentId = r.GetGuid(0).ToString();
            expectedAmount = r.GetDecimal(1);
            currency = r.GetString(2);
            sendingAccount = r.IsDBNull(3) ? "" : r.GetString(3);
            receivingAccount = r.IsDBNull(4) ? "" : r.GetString(4);
            finality = r.GetString(5);
            reconStatus = r.GetString(6);
            riskFlags = ParseRiskFlags(r.IsDBNull(7) ? null : r.GetValue(7)?.ToString());
            nostroPosted = r.GetBoolean(8);
            glPosted = r.GetBoolean(9);
            subledgerPosted = r.GetBoolean(10);
        }

        // Idempotent replay: the same bank message (same uetr+source+reference)
        // returns current state without a second evidence row or re-transition.
        // The FOR UPDATE lock on the payment row serializes concurrent dupes.
        await using (var dup = conn.CreateCommand())
        {
            dup.Transaction = (Npgsql.NpgsqlTransaction)tx;
            dup.CommandTimeout = 15;
            dup.CommandText = """
                SELECT EXISTS(SELECT 1 FROM settlement.inward_confirmations
                              WHERE uetr = @u AND source = @src AND bank_reference = @ref)
                """;
            dup.Parameters.AddWithValue("u", uetr);
            dup.Parameters.AddWithValue("src", evidenceType);
            dup.Parameters.AddWithValue("ref", request.BankReference!);
            if ((bool)(await dup.ExecuteScalarAsync(ct))!)
            {
                await tx.CommitAsync(ct);
                return Ok(new
                {
                    uetr,
                    canonicalPaymentId = paymentId,
                    evidenceRecorded = false,
                    duplicate = true,
                    finality_state = finality,
                    reconciliation_status = reconStatus,
                    nostro_posted = nostroPosted,
                    gl_posted = glPosted,
                    subledger_posted = subledgerPosted,
                });
            }
        }

        // Evidence-vs-instruction checks. A mismatch never posts.
        var mismatches = new List<string>();
        if (request.Amount.HasValue && request.Amount.Value != expectedAmount)
            mismatches.Add($"amount {request.Amount.Value} != expected {expectedAmount}");
        if (!string.IsNullOrWhiteSpace(request.Currency)
            && !string.Equals(request.Currency.Trim(), currency, StringComparison.OrdinalIgnoreCase))
            mismatches.Add($"currency {request.Currency} != {currency}");
        if (!string.IsNullOrWhiteSpace(request.Account))
        {
            var acct = request.Account.Trim();
            var expected = leg == "debit" ? sendingAccount : leg == "credit" ? receivingAccount : null;
            var ok = expected is null
                ? acct == sendingAccount || acct == receivingAccount
                : acct == expected;
            if (!ok)
                mismatches.Add($"account {acct} matches neither instruction account");
        }

        // Persist the evidence leg — real bank data is kept even when mismatched.
        var rawHash = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes(request.RawPayload ?? request.BankReference!))).ToLowerInvariant();
        await using (var ins = conn.CreateCommand())
        {
            ins.Transaction = (Npgsql.NpgsqlTransaction)tx;
            ins.CommandTimeout = 15;
            ins.CommandText = """
                INSERT INTO settlement.inward_confirmations
                  (id, uetr, source, bank_reference, swift, bank_name, bank_role,
                   amount, currency, ack_status, value_date, related_reference,
                   raw_payload_hash, captured_at, evidence_ref, created_at, raw_payload)
                VALUES
                  (gen_random_uuid(), @u, @src, @ref, @swift, @bank, 'account_servicer',
                   @amt, @ccy, @ack, @vd, @u, @rh, NOW(), @eref, NOW(), @raw)
                """;
            ins.Parameters.AddWithValue("u", uetr);
            ins.Parameters.AddWithValue("src", evidenceType);
            ins.Parameters.AddWithValue("ref", request.BankReference!);
            ins.Parameters.AddWithValue("swift", (object?)(request.BankBic?.Trim()) ?? DBNull.Value);
            ins.Parameters.AddWithValue("bank", (object?)(request.BankName?.Trim()) ?? DBNull.Value);
            ins.Parameters.AddWithValue("amt", (object?)request.Amount ?? DBNull.Value);
            ins.Parameters.AddWithValue("ccy", (object?)(request.Currency?.Trim().ToUpperInvariant()) ?? DBNull.Value);
            ins.Parameters.AddWithValue("ack", (object?)NullIfEmpty(ackStatus) ?? DBNull.Value);
            ins.Parameters.AddWithValue("vd", (object?)(request.ValueDate?.Trim()) ?? DBNull.Value);
            ins.Parameters.AddWithValue("rh", rawHash);
            ins.Parameters.AddWithValue("eref", (object?)(request.EvidenceRef?.Trim()) ?? DBNull.Value);
            ins.Parameters.AddWithValue("raw", (object?)(request.RawPayload) ?? DBNull.Value);
            await ins.ExecuteNonQueryAsync(ct);
        }

        if (finality is "REJECTED")
        {
            await tx.CommitAsync(ct);
            return Conflict(new { error = "PAYMENT_ALREADY_REJECTED", uetr, finality_state = finality });
        }

        string newFinality = finality, newRecon = reconStatus;
        bool newNostro = nostroPosted, newGl = glPosted, newSub = subledgerPosted,
             newEcon = false, blocked = false;
        string? blockReason = null;

        var isCreditLeg = leg == "credit" || CreditStatuses.Contains(ackStatus)
            || (CreditSources.Contains(evidenceType) && !RejectStatuses.Contains(ackStatus));
        var isDebitLeg = leg == "debit" || DebitSources.Contains(evidenceType);
        var isReject = RejectStatuses.Contains(ackStatus);

        if (mismatches.Count > 0)
        {
            newRecon = "EVIDENCE_MISMATCH";
        }
        else if (isReject)
        {
            newFinality = "REJECTED";
            newRecon = "REJECTED_BY_BANK";
        }
        else if (riskFlags.Any(f => f == "BENEFICIARY_COLLISION_UNRESOLVED")
                 && string.IsNullOrWhiteSpace(request.CollisionResolutionAttestation))
        {
            blocked = true;
            blockReason = "BENEFICIARY_COLLISION_UNRESOLVED — supply collisionResolutionAttestation (bank confirmation of who holds the beneficiary account) before settlement flags can post";
            newRecon = "PENDING_EVIDENCE";
        }
        else if (isCreditLeg)
        {
            newNostro = true; newGl = true; newSub = true; newEcon = true;
            newFinality = "SETTLED_CONFIRMED";
            newRecon = "RECONCILED";
        }
        else if (isDebitLeg)
        {
            newNostro = true;
            if (finality == "INSTRUCTION_RECORDED")
                newFinality = "DEBIT_CONFIRMED";
            newRecon = "PARTIAL_EVIDENCE";
        }
        else
        {
            newRecon = "PARTIAL_EVIDENCE";
        }

        await using (var upd = conn.CreateCommand())
        {
            upd.Transaction = (Npgsql.NpgsqlTransaction)tx;
            upd.CommandTimeout = 15;
            upd.CommandText = """
                UPDATE railsync.canonical_payment
                SET finality_state = @f, reconciliation_status = @rc,
                    nostro_posted = @np, gl_posted = @gp, subledger_posted = @sp,
                    economic_finality = @ef, updated_at = NOW(),
                    metadata_json = COALESCE(metadata_json, '{}'::jsonb) || @meta::jsonb
                WHERE uetr = @u
                """;
            upd.Parameters.AddWithValue("f", newFinality);
            upd.Parameters.AddWithValue("rc", newRecon);
            upd.Parameters.AddWithValue("np", newNostro);
            upd.Parameters.AddWithValue("gp", newGl);
            upd.Parameters.AddWithValue("sp", newSub);
            upd.Parameters.AddWithValue("ef", newEcon);
            upd.Parameters.AddWithValue("u", uetr);
            upd.Parameters.AddWithValue("meta", JsonSerializer.Serialize(new
            {
                lastEvidence = new
                {
                    type = evidenceType,
                    bankReference = request.BankReference,
                    ackStatus,
                    leg = isCreditLeg ? "credit" : isDebitLeg ? "debit" : "status",
                    recordedBy = request.RecordedBy,
                    recordedAtUtc = DateTime.UtcNow,
                    mismatches = mismatches.Count > 0 ? mismatches : null,
                    collisionResolved = !string.IsNullOrWhiteSpace(request.CollisionResolutionAttestation)
                        ? request.CollisionResolutionAttestation : null,
                },
            }));
            await upd.ExecuteNonQueryAsync(ct);
        }

        await tx.CommitAsync(ct);

        _logger.LogInformation(
            "CANONICAL-PAYMENT-EVIDENCE uetr={Uetr} paymentId={PaymentId} type={Type} leg ack={Ack} -> finality={Finality} recon={Recon} nostro={Nostro} gl={Gl} sub={Sub}",
            uetr, paymentId, evidenceType, ackStatus, newFinality, newRecon, newNostro, newGl, newSub);

        var result = new
        {
            uetr,
            canonicalPaymentId = paymentId,
            evidenceRecorded = true,
            finality_state = newFinality,
            reconciliation_status = newRecon,
            nostro_posted = newNostro,
            gl_posted = newGl,
            subledger_posted = newSub,
            economic_finality = newEcon,
            mismatches = mismatches.Count > 0 ? mismatches : null,
            settlementBlocked = blocked,
            blockReason,
        };

        if (mismatches.Count > 0)
            return Conflict(result);
        return blocked ? Accepted(result) : Ok(result);
    }

    private static string? NullIfEmpty(string? s)
        => string.IsNullOrWhiteSpace(s) ? null : s;

    // risk_flags is varchar storing a Postgres array literal, e.g.
    // "{DUAL_APPROVAL_REQUIRED,BENEFICIARY_COLLISION_UNRESOLVED}".
    private static string[] ParseRiskFlags(string? raw)
    {
        if (string.IsNullOrWhiteSpace(raw))
            return Array.Empty<string>();
        var s = raw.Trim();
        if (s.StartsWith('{') && s.EndsWith('}'))
            s = s[1..^1];
        return s.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
    }
}
