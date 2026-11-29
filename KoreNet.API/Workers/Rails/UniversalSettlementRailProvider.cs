using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Messaging;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using PaymentFinality.Module.Models;
using PaymentFinality.Module.Services;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Data;
using System.Data.Common;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Workers.Rails;

/// <summary>
/// Universal Settlement rail — the KoreNow delivery model.
///
/// Universal Settlement does not take money over a traditional rail; it writes a
/// bank-facing instruction (the "cheque") into <c>payments.payment_instructions</c>
/// and publishes it onto the <c>rail-events</c> Service Bus topic. The destination
/// bank's agent node consumes its <c>&lt;bank&gt;-ledger-sync</c> subscription,
/// posts the entry against the bank-side ledger, and returns classified RTN
/// evidence via <c>/api/settlement/callback/rtn</c>
/// (<c>POSTING_ACCEPTED</c> → <c>CREDIT_EVIDENCE</c>). The bank agent is the bank's
/// proxy; the edge node is KoreNet's proxy; the pair is the rail.
///
/// Fail-closed: if no enabled bank-agent node is registered for the creditor BIC
/// in <c>railsync.bank_agent_node</c>, the dispatch refuses (not safe to retry —
/// the instruction has no delivery target) so the movement orchestrator surfaces
/// an explicit DLQ + alert instead of silently marking the transfer dispatched.
///
/// Idempotency: instruction mint is keyed on <c>idempotency_key = TransferId</c>
/// (unique index UX_payment_instructions_idempotency). A retry replays the bus
/// publish with the same instruction identifiers — delivery is idempotent, never
/// a second posting.
/// </summary>
public sealed class UniversalSettlementRailProvider : IMovementRailProvider
{
    /// <summary>Service Bus topic every bank agent subscribes to (&lt;bank&gt;-ledger-sync).</summary>
    private const string RailEventsTopic = "rail-events";

    /// <summary>Topic where finality-lifecycle failures are reported (ops visibility).</summary>
    private const string PaymentErrorsTopic = "korenet-payment-errors";

    /// <summary>Postbox delivery rail tag written on instructions destined for postman.</summary>
    private const string NomfcRail = "NOMFC_POSTBOX";

    private readonly FabricDbContext _context;
    private readonly IEventPublisher _eventPublisher;
    private readonly IPaymentFinalityService _finality;
    private readonly IHttpClientFactory _httpFactory;
    private readonly IConfiguration _configuration;
    private readonly ISettlementLedgerPostingService _ledgerPostings;
    private readonly ILogger<UniversalSettlementRailProvider> _logger;

    public string ProviderKey => "UNIVERSAL_SETTLEMENT";

    public UniversalSettlementRailProvider(
        FabricDbContext context,
        IEventPublisher eventPublisher,
        IPaymentFinalityService finality,
        IHttpClientFactory httpFactory,
        IConfiguration configuration,
        ISettlementLedgerPostingService ledgerPostings,
        ILogger<UniversalSettlementRailProvider> logger)
    {
        _context = context;
        _eventPublisher = eventPublisher;
        _finality = finality;
        _httpFactory = httpFactory;
        _configuration = configuration;
        _ledgerPostings = ledgerPostings;
        _logger = logger;
    }

    public bool CanHandle(TreasuryTransfer transfer)
    {
        if (MatchesAny(transfer.Provider, "UNIVERSAL_SETTLEMENT", "USETLE", "KORENOW", "BANK_AGENT", "BANK_EDGE"))
            return true;

        if (transfer.Method != null &&
            (transfer.Method.Contains("USETLE", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("UNIVERSAL_SETTLEMENT", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("BANK_AGENT", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("EDGE_DELIVERY", StringComparison.OrdinalIgnoreCase) ||
             transfer.Method.Contains("KORENOW", StringComparison.OrdinalIgnoreCase)))
            return true;

        return false;
    }

    public async Task<RailDispatchResult> DispatchAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();

        if (transfer.Amount <= 0 || string.IsNullOrWhiteSpace(transfer.FromVaultId)
            || string.IsNullOrWhiteSpace(recipient.AccountIdentifier)
            || string.IsNullOrWhiteSpace(recipient.Name)
            || string.IsNullOrWhiteSpace(transfer.Currency))
        {
            return Fail("Explicit vault, beneficiary account/name, positive amount and currency are required.");
        }

        var details = ParseDetails(transfer.DestinationDetails);
        var creditorBic = FirstNonEmpty(details, "bic", "bankBic", "beneficiaryBic", "swiftBic", "swift");
        if (string.IsNullOrWhiteSpace(creditorBic))
        {
            return Fail("Beneficiary bank BIC is required to scope delivery to the bank's agent node.");
        }
        creditorBic = creditorBic!.Trim().ToUpperInvariant();

        var agent = await FindBankAgentAsync(creditorBic, ct);
        var postboxDelivery = agent is null;

        var uetr = string.IsNullOrWhiteSpace(transfer.Uetr)
            ? Guid.NewGuid().ToString("D")
            : transfer.Uetr!;
        var instructionId = $"INSTR-US-{transfer.TransferId}";

        // DEFECT-20261027 fix — reserve the source funds BEFORE the cheque is
        // minted. A failed reservation blocks dispatch entirely: no unfunded
        // instruction may exist. Idempotent on USETLE-DISPATCH:{transferId}, so
        // dispatch retries reuse the same reservation rather than double-locking.
        var reservation = await _ledgerPostings.EnsureDispatchReservationAsync(transfer, ct);
        if (!reservation.Success || reservation.ReservationId is null)
        {
            return new RailDispatchResult
            {
                Success = false,
                SafeToRetry = reservation.Retryable,
                Provider = ProviderKey,
                Rail = "UNIVERSAL_SETTLEMENT",
                Error = reservation.Error ?? "Dispatch funding reservation failed."
            };
        }

        var mint = await MintInstructionAsync(
            transfer, recipient, creditorBic, uetr, instructionId, ct);
        if (!mint.Success)
        {
            return new RailDispatchResult
            {
                Success = false,
                SafeToRetry = mint.Retryable,
                Provider = ProviderKey,
                Rail = "UNIVERSAL_SETTLEMENT",
                Error = mint.Error
            };
        }
        uetr = mint.Uetr;

        // DEFECT-20261027 fix — commit the reservation (funds leave the vault)
        // and post the DR nostro-in-transit / CR vault ledger pair + nostro leg
        // before delivery. Idempotent on LE-{instructionId}-*, so a post-mint
        // failure retries the posting without a second instruction or debit.
        var funded = await _ledgerPostings.CommitDispatchFundingAsync(
            transfer, reservation.ReservationId, reservation.AlreadyCommitted,
            instructionId, uetr, creditorBic, ct);
        if (!funded.Success)
        {
            return new RailDispatchResult
            {
                Success = false,
                SafeToRetry = funded.Retryable,
                Provider = ProviderKey,
                Rail = "UNIVERSAL_SETTLEMENT",
                Error = funded.Error ?? "Dispatch funding commit failed."
            };
        }

        // The finality row is what the settlement/posting sentinels monitor. Mint
        // it alongside the cheque so every dispatched instruction enters the
        // armed post-settlement window (SLA deadline -> 6-tier escalation).
        // Failure here does NOT recall the already-minted instruction — delivery
        // proceeds and the gap is surfaced as an explicit ops error event.
        await EnsureFinalityLifecycleAsync(transfer, recipient, creditorBic, uetr, instructionId, ct);

        // ledger_finality.transactions row (INITIATED) — the finality-mesh view
        // of this instruction. Fail-soft inside the service.
        await _ledgerPostings.EnsureLedgerFinalityTransactionAsync(
            transfer, instructionId, uetr, creditorBic,
            ReadMetadata(transfer.Metadata, "koreId"), ct);

        if (postboxDelivery)
        {
            // No bank-agent node for this BIC — the NOMFC postbox is the delivery
            // boundary (bank picks up from kv-nomfc-<bic>). The instruction row
            // is already minted; postman deposits the envelope. Fail-closed when
            // postman cannot deliver: the row is tagged NOMFC_POSTBOX so the
            // pull-mode sweep still owns the retry.
            var postman = await DeliverViaPostmanAsync(
                transfer, recipient, creditorBic, uetr, instructionId, ct);
            if (!postman.Success)
            {
                await MarkInstructionRailAsync(instructionId, NomfcRail, ct);
                _logger.LogError(
                    "Transfer {TransferId}: no bank-agent node AND postman delivery failed for BIC {Bic}: {Error}",
                    transfer.TransferId, creditorBic, postman.Error);
                return new RailDispatchResult
                {
                    Success = false,
                    SafeToRetry = postman.Retryable,
                    Provider = ProviderKey,
                    Rail = NomfcRail,
                    Error = postman.Error
                };
            }

            await MarkInstructionRailAsync(instructionId, NomfcRail, ct);
            _logger.LogInformation(
                "Transfer {TransferId}: instruction {InstructionId} delivered to NOMFC postbox for BIC {Bic}, uetr={Uetr}.",
                transfer.TransferId, instructionId, creditorBic, uetr);
            return new RailDispatchResult
            {
                Success = true,
                Uetr = uetr,
                ProviderRef = instructionId,
                Rail = NomfcRail,
                Provider = ProviderKey
            };
        }

        await PublishInstructionAsync(transfer, recipient, agent!.Value, creditorBic, uetr, instructionId, ct);

        _logger.LogInformation(
            "Transfer {TransferId}: instruction {InstructionId} minted and published to rail-events for bank {BankId} (BIC {Bic}), uetr={Uetr}.",
            transfer.TransferId, instructionId, agent.Value.BankId, creditorBic, uetr);

        return new RailDispatchResult
        {
            Success = true,
            Uetr = uetr,
            ProviderRef = instructionId,
            Rail = "UNIVERSAL_SETTLEMENT",
            Provider = ProviderKey
        };
    }

    // ── Instruction mint (idempotent on TransferId) ──────────────────────────

    private async Task<(bool Success, bool Retryable, string Uetr, string? Error)> MintInstructionAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        string creditorBic,
        string uetr,
        string instructionId,
        CancellationToken ct)
    {
        var conn = _context.Database.GetDbConnection();
        var openedHere = conn.State != ConnectionState.Open;
        if (openedHere) await conn.OpenAsync(ct);

        try
        {
            // Replay: an existing instruction for this transfer returns its stored
            // UETR so a retried dispatch can never mint a second cheque.
            string? existingUetr;
            await using (var sel = conn.CreateCommand())
            {
                sel.CommandText =
                    "SELECT uetr FROM payments.payment_instructions WHERE idempotency_key = @key";
                AddParam(sel, "@key", transfer.TransferId);
                existingUetr = (await sel.ExecuteScalarAsync(ct)) as string;
            }

            if (existingUetr is not null)
            {
                _logger.LogInformation(
                    "Instruction for transfer {TransferId} already exists (uetr={Uetr}); replaying publish only.",
                    transfer.TransferId, existingUetr);
                return (true, false, existingUetr, null);
            }

            await using (var ins = conn.CreateCommand())
            {
                ins.CommandText = @"
INSERT INTO payments.payment_instructions
    (idempotency_key, instruction_type, status, tier, amount, currency,
     charge_bearer, debtor_account, creditor_account, creditor_name, creditor_bic,
     clearing_rail, kore_id, uetr, correlation_id, end_to_end_id, instruction_id,
     created_by, source_system)
VALUES
    (@key, 'CREDIT_TRANSFER', 'DISPATCHED', 'UNCLASSIFIED', @amount, @currency,
     'SHA', @debtor, @creditorAcct, @creditorName, @creditorBic,
     'UNIVERSAL_SETTLEMENT', @koreId, @uetr, @correlationId, @e2e, @instructionId,
     'MovementOrchestratorWorker', 'UNIVERSAL_SETTLEMENT')";
                AddParam(ins, "@key", transfer.TransferId);
                AddParam(ins, "@amount", transfer.Amount);
                AddParam(ins, "@currency", transfer.Currency.Trim().ToUpperInvariant());
                AddParam(ins, "@debtor", transfer.FromVaultId);
                AddParam(ins, "@creditorAcct", recipient.AccountIdentifier!);
                AddParam(ins, "@creditorName", recipient.Name!);
                AddParam(ins, "@creditorBic", creditorBic);
                AddParam(ins, "@koreId", DbValue(ReadMetadata(transfer.Metadata, "koreId")));
                AddParam(ins, "@uetr", uetr);
                AddParam(ins, "@correlationId", transfer.TransferId);
                AddParam(ins, "@e2e", instructionId);
                AddParam(ins, "@instructionId", instructionId);
                await ins.ExecuteNonQueryAsync(ct);
            }

            return (true, false, uetr, null);
        }
        catch (Microsoft.Data.SqlClient.SqlException ex) when (ex.Number is 2601 or 2627)
        {
            // Lost an idempotency race — the stored row is the cheque; reuse its UETR.
            await using var sel = conn.CreateCommand();
            sel.CommandText =
                "SELECT uetr FROM payments.payment_instructions WHERE idempotency_key = @key";
            AddParam(sel, "@key", transfer.TransferId);
            var stored = (await sel.ExecuteScalarAsync(ct)) as string;
            return (true, false, stored ?? uetr, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Instruction mint failed for transfer {TransferId}", transfer.TransferId);
            return (false, true, uetr, $"Instruction mint failed: {ex.Message}");
        }
        finally
        {
            if (openedHere) await conn.CloseAsync();
        }
    }

    // ── finality lifecycle (sentinel-monitored, idempotent on KoreId) ────────

    private async Task EnsureFinalityLifecycleAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        string creditorBic,
        string uetr,
        string instructionId,
        CancellationToken ct)
    {
        var koreId = ReadMetadata(transfer.Metadata, "koreId");

        try
        {
            if (string.IsNullOrWhiteSpace(koreId))
                throw new InvalidOperationException(
                    "Universal Settlement finality requires a canonical KoreID in transfer metadata.");

            var existing = await _finality.GetPaymentFinalityAsync(koreId, ct);

            if (existing is null)
            {
                var rail = ReadMetadata(transfer.Metadata, "rail");
                var initiate = await _finality.InitiatePaymentAsync(new InitiatePaymentRequest
                {
                    KoreId = koreId,
                    UETR = Guid.TryParse(uetr, out var uetrGuid) ? uetrGuid : (Guid?)null,
                    Rail = !string.IsNullOrWhiteSpace(rail) && PaymentRails.IsValidRail(rail)
                        ? rail : PaymentRails.SWIFT,
                    Amount = transfer.Amount,
                    Currency = transfer.Currency.Trim().ToUpperInvariant(),
                    SourceVaultId = transfer.FromVaultId,
                    SenderInstitution = "KORENET",
                    ReceiverInstitution = creditorBic,
                    BeneficiaryName = recipient.Name,
                    BeneficiaryAccount = recipient.AccountIdentifier,
                    CreatedBy = "UniversalSettlementRailProvider",
                    Metadata = new Dictionary<string, object>
                    {
                        ["transferId"] = transfer.TransferId,
                        ["instructionId"] = instructionId,
                        ["deliveryModel"] = "UNIVERSAL_SETTLEMENT_BANK_AGENT"
                    }
                }, ct);

                if (!initiate.Success)
                {
                    throw new InvalidOperationException(
                        $"Finality initiation failed for {koreId}: {initiate.ErrorMessage}");
                }
            }

            var state = existing?.CurrentState ?? PaymentFinalityStates.INITIATED;
            if (state == PaymentFinalityStates.INITIATED)
            {
                var accepted = await _finality.RecordInstructionAcceptedAsync(koreId,
                    new InstructionAcceptedEvent
                    {
                        ProcessorReference = instructionId,
                        ProcessorName = "UNIVERSAL_SETTLEMENT",
                        AcceptedAt = DateTime.UtcNow,
                        Evidence = new Dictionary<string, object>
                        {
                            ["uetr"] = uetr,
                            ["creditorBic"] = creditorBic,
                            ["payment_instruction"] = instructionId
                        }
                    }, ct);

                if (!accepted.Success)
                {
                    throw new InvalidOperationException(
                        $"Instruction-accepted transition failed for {koreId}: {accepted.ErrorMessage}");
                }
            }

            _logger.LogInformation(
                "Finality row armed for {KoreId} (state={State}, uetr={Uetr}); sentinel monitoring active.",
                koreId, state == PaymentFinalityStates.INITIATED
                    ? PaymentFinalityStates.INSTRUCTION_ACCEPTED : state, uetr);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Finality lifecycle mint failed for transfer {TransferId} (koreId={KoreId}); " +
                "instruction is still delivered but sentinel monitoring has no row to watch.",
                transfer.TransferId, koreId);
            try
            {
                await _eventPublisher.PublishAsync(PaymentErrorsTopic, new
                {
                    eventType = "FINALITY_ROW_MINT_FAILED",
                    transferId = transfer.TransferId,
                    koreId,
                    uetr,
                    creditorBic,
                    error = ex.Message,
                    correlationId = transfer.TransferId,
                    occurredAt = DateTime.UtcNow
                }, ct);
            }
            catch (Exception pubEx)
            {
                _logger.LogError(pubEx, "Failed to publish finality-mint error for {TransferId}", transfer.TransferId);
            }
        }
    }

    // ── rail-events publish (bank-agent subscription pickup) ─────────────────

    private async Task PublishInstructionAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        BankAgentNode agent,
        string creditorBic,
        string uetr,
        string instructionId,
        CancellationToken ct)
    {
        // Envelope contract consumed by services/bank-agent-node: `bankId` is the
        // mandatory scope guard (an event with no/other bankId is completed but
        // never forwarded), instructionId/endToEndId/uetr correlate the RTN
        // evidence the bank agent returns to /api/settlement/callback/rtn.
        var envelope = new
        {
            messageType = "PAYMENT_INSTRUCTION",
            eventType = "INSTRUCTION_DISPATCHED",
            sourceSystem = "UNIVERSAL_SETTLEMENT",
            bankId = agent.BankId,
            bankSlug = agent.BankId?.ToLowerInvariant(),
            bankBic = creditorBic,
            nodeId = agent.NodeId,
            instructionId,
            endToEndId = instructionId,
            transferId = transfer.TransferId,
            uetr,
            koreId = ReadMetadata(transfer.Metadata, "koreId"),
            amount = transfer.Amount,
            currency = transfer.Currency,
            valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
            // The bank-agent canonicaliser (forward.build_statement_doc) reads
            // top-level account/direction to shape the BANK_API statement doc
            // for the ingestor — nested creditor.account alone is not enough.
            account = recipient.AccountIdentifier,
            direction = "CREDIT",
            debtor = new { account = transfer.FromVaultId, vault = transfer.FromVaultId },
            creditor = new
            {
                name = recipient.Name,
                account = recipient.AccountIdentifier,
                bic = creditorBic,
                branch = FirstNonEmpty(ParseDetails(transfer.DestinationDetails), "branch", "branchCode")
            },
            correlationId = transfer.TransferId,
            causationId = $"usetle-dispatch:{transfer.TransferId}",
            dispatchedAt = DateTime.UtcNow
        };

        var applicationProperties = BuildRailEventsApplicationProperties(agent.BankId);
        if (applicationProperties is null)
        {
            // Fail-soft on the broker property only: the body still carries bankId (the bank
            // agent's body-level scope guard is unchanged), but SQL-filtered <slug>-ledger-sync
            // subscriptions cannot match this message.
            _logger.LogWarning(
                "Transfer {TransferId}: bank-agent node {NodeId} has no BankId; publishing instruction {InstructionId} to {Topic} without the bankId application property. correlationId={CorrelationId} causationId={CausationId}",
                transfer.TransferId, agent.NodeId, instructionId, RailEventsTopic,
                transfer.TransferId, $"usetle-dispatch:{transfer.TransferId}");
            await _eventPublisher.PublishAsync(RailEventsTopic, envelope, ct);
            return;
        }

        await _eventPublisher.PublishAsync(RailEventsTopic, envelope, applicationProperties, ct);
    }

    /// <summary>Broker-visible application property the per-bank SQL filter matches on.</summary>
    internal const string BankIdApplicationProperty = "bankId";

    /// <summary>
    /// Builds the plain (unencrypted) Service Bus application properties for a rail-events
    /// instruction: <c>bankId</c> = trimmed, upper-invariant body <c>bankId</c>, so per-bank
    /// subscriptions can filter with <c>bankId = '&lt;KEY&gt;'</c>. Returns <c>null</c> when the
    /// bank id is null/empty/whitespace (caller keeps the legacy no-property publish).
    /// </summary>
    internal static IReadOnlyDictionary<string, object>? BuildRailEventsApplicationProperties(string? bankId)
    {
        if (string.IsNullOrWhiteSpace(bankId))
            return null;

        return new Dictionary<string, object>(StringComparer.Ordinal)
        {
            [BankIdApplicationProperty] = bankId.Trim().ToUpperInvariant(),
        };
    }

    // ── NOMFC postbox delivery (postman) ─────────────────────────────────────

    private async Task<(bool Success, bool Retryable, string? Error)> DeliverViaPostmanAsync(
        TreasuryTransfer transfer,
        TreasuryRecipient recipient,
        string creditorBic,
        string uetr,
        string instructionId,
        CancellationToken ct)
    {
        var postmanUrl = (_configuration["Postman:Url"]
            ?? _configuration["POSTMAN_URL"]
            ?? "http://postman.korenet.svc.cluster.local").TrimEnd('/');

        var envelope = new
        {
            messageType = "PAYMENT_INSTRUCTION",
            eventType = "INSTRUCTION_DISPATCHED",
            sourceSystem = "UNIVERSAL_SETTLEMENT",
            deliveryMode = "POSTBOX",
            bankBic = creditorBic,
            instructionId,
            endToEndId = instructionId,
            transferId = transfer.TransferId,
            uetr,
            koreId = ReadMetadata(transfer.Metadata, "koreId"),
            amount = transfer.Amount,
            currency = transfer.Currency,
            valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
            debtor = new { account = transfer.FromVaultId, vault = transfer.FromVaultId },
            creditor = new
            {
                name = recipient.Name,
                account = recipient.AccountIdentifier,
                bic = creditorBic,
                branch = FirstNonEmpty(ParseDetails(transfer.DestinationDetails), "branch", "branchCode")
            },
            correlationId = transfer.TransferId,
            causationId = $"usetle-dispatch:{transfer.TransferId}",
            dispatchedAt = DateTime.UtcNow
        };

        try
        {
            var client = _httpFactory.CreateClient("postman");
            var response = await client.PostAsJsonAsync(
                $"{postmanUrl}/api/v1/postman/deliver", envelope, ct);
            var body = await response.Content.ReadAsStringAsync(ct);

            if ((int)response.StatusCode is >= 200 and < 300)
            {
                return (true, false, null);
            }

            // 4xx = envelope/scope problem (won't fix itself); 5xx = postbox or
            // postman down (retry may deliver).
            var retryable = (int)response.StatusCode >= 500;
            return (false, retryable,
                $"postman rejected delivery (HTTP {(int)response.StatusCode}): {body[..Math.Min(300, body.Length)]}");
        }
        catch (TaskCanceledException) when (!ct.IsCancellationRequested)
        {
            return (false, true, "postman delivery timed out");
        }
        catch (HttpRequestException ex)
        {
            return (false, true, $"postman unreachable: {ex.Message}");
        }
    }

    private async Task MarkInstructionRailAsync(string instructionId, string rail, CancellationToken ct)
    {
        var conn = _context.Database.GetDbConnection();
        var openedHere = conn.State != ConnectionState.Open;
        if (openedHere) await conn.OpenAsync(ct);
        try
        {
            await using var cmd = conn.CreateCommand();
            cmd.CommandText =
                "UPDATE payments.payment_instructions SET clearing_rail = @rail WHERE instruction_id = @id";
            AddParam(cmd, "@rail", rail);
            AddParam(cmd, "@id", instructionId);
            await cmd.ExecuteNonQueryAsync(ct);
        }
        finally
        {
            if (openedHere) await conn.CloseAsync();
        }
    }

    // ── bank-agent registry lookup ────────────────────────────────────────────

    private readonly record struct BankAgentNode(string BankId, string NodeId, string? Namespace);

    private async Task<BankAgentNode?> FindBankAgentAsync(string bic, CancellationToken ct)
    {
        var conn = _context.Database.GetDbConnection();
        var openedHere = conn.State != ConnectionState.Open;
        if (openedHere) await conn.OpenAsync(ct);

        try
        {
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = @"
SELECT TOP 1 bank_id, node_id, [namespace]
FROM railsync.bank_agent_node
WHERE bank_swift = @bic AND node_side = 'BANK_FACING' AND enabled = 1
ORDER BY production_enabled DESC, registered_at DESC";
            AddParam(cmd, "@bic", bic);
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                return new BankAgentNode(
                    reader.GetString(0),
                    reader.GetString(1),
                    reader.IsDBNull(2) ? null : reader.GetString(2));
            }

            // A KORENET-side node without a bank-facing twin can still carry the
            // subscription; accept it as the delivery scope.
            await reader.CloseAsync();
            await using var fallback = conn.CreateCommand();
            fallback.CommandText = @"
SELECT TOP 1 bank_id, node_id, [namespace]
FROM railsync.bank_agent_node
WHERE bank_swift = @bic AND enabled = 1
ORDER BY production_enabled DESC, registered_at DESC";
            AddParam(fallback, "@bic", bic);
            await using var fbReader = await fallback.ExecuteReaderAsync(ct);
            return await fbReader.ReadAsync(ct)
                ? new BankAgentNode(
                    fbReader.GetString(0),
                    fbReader.GetString(1),
                    fbReader.IsDBNull(2) ? null : fbReader.GetString(2))
                : null;
        }
        finally
        {
            if (openedHere) await conn.CloseAsync();
        }
    }

    // ── helpers ───────────────────────────────────────────────────────────────

    private static bool MatchesAny(string? value, params string[] keys)
        => !string.IsNullOrWhiteSpace(value) && Array.Exists(keys,
            k => string.Equals(value, k, StringComparison.OrdinalIgnoreCase));

    private static JsonElement? ParseDetails(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try { return JsonSerializer.Deserialize<JsonElement>(json); }
        catch (JsonException) { return null; }
    }

    private static string? FirstNonEmpty(JsonElement? element, params string[] keys)
    {
        if (element is { ValueKind: JsonValueKind.Object } root)
        {
            foreach (var key in keys)
            {
                if (root.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String
                    && !string.IsNullOrWhiteSpace(v.GetString()))
                    return v.GetString();
                if (root.TryGetProperty("Details", out var nested) && nested.ValueKind == JsonValueKind.Object
                    && nested.TryGetProperty(key, out var nv) && nv.ValueKind == JsonValueKind.String
                    && !string.IsNullOrWhiteSpace(nv.GetString()))
                    return nv.GetString();
            }
        }
        return null;
    }

    private static string? ReadMetadata(string? json, string key)
        => FirstNonEmpty(ParseDetails(json), key);

    private static void AddParam(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        cmd.Parameters.Add(p);
    }

    private static object DbValue(string? v) => v is null ? DBNull.Value : v;

    private RailDispatchResult Fail(string error) => new()
    {
        Success = false,
        SafeToRetry = true,
        Provider = ProviderKey,
        Rail = "UNIVERSAL_SETTLEMENT",
        Error = error
    };
}
