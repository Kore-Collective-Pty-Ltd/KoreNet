using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Services.Wise;

namespace KoreNet.API.Wise.Tests;

/// <summary>
/// Sandbox acceptance checks for the parts of WISE-T01..T13 that KoreNet code
/// enforces. Passing these does not certify a control: T02, T03, T05, T06 and
/// T13 also need production-profile, treasury, vault and compliance evidence.
/// </summary>
public sealed class WiseAcceptanceTests : IDisposable
{
    private readonly WiseTestHarness _h = new();

    public void Dispose() => _h.Dispose();

    private async Task<WiseWebhookReceipt> DeliverAndDrainAsync(byte[] body)
    {
        var result = await _h.DeliverAsync(body);
        Assert.Equal(200, result.StatusCode);
        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        return _h.Store.Rows.Values.Single(r => r.PayloadSha256 == Sha(body));
    }

    private static string Sha(byte[] body) => Convert.ToHexString(SHA256.HashData(body)).ToLowerInvariant();

    // ── T01 Account mapping ────────────────────────────────────────────────

    [Fact]
    public async Task WISE_T01_EventForUnknownProfile_IsQuarantined_AndNotPublished()
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent", profileId: "999"));
        Assert.Equal(WiseWebhookReceiptStatus.Quarantined, r.Status);
        Assert.Equal("UNKNOWN_PROFILE", r.StatusReason);
        Assert.Empty(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T01_Quarantine_IsRoutedToEventBus_WithEvidenceRef()
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent", profileId: "999"));
        var (topic, message) = Assert.Single(_h.Bus.Exceptions);
        Assert.Equal("wise.webhook.exception", topic);
        var json = System.Text.Json.JsonSerializer.Serialize(message);
        Assert.Contains("UNKNOWN_PROFILE", json);
        Assert.Contains($"wise_webhook_receipt:{r.Id}", json);
        Assert.DoesNotContain("outgoing_payment_sent", json);
    }

    [Fact]
    public async Task WISE_T01_NoConfiguredProfile_QuarantinesEverything()
    {
        _h.Settings.Remove("WiseBusiness:ProfileId");
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent"));
        Assert.Equal("PROFILE_NOT_CONFIGURED", r.StatusReason);
        Assert.Empty(_h.Bus.Economic);
    }

    // ── T04 Beneficiary / correlation: ambiguity blocked ───────────────────

    [Fact]
    public async Task WISE_T04_UnknownTransfer_IsQuarantined_AndCreatesNothing()
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent", transferId: "555"));
        Assert.Equal(WiseWebhookReceiptStatus.Quarantined, r.Status);
        Assert.Equal("UNKNOWN_TRANSFER", r.StatusReason);
        Assert.Empty(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T04_KnownTransfer_CorrelatesToImmutableKoreNetId()
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent"));
        Assert.Equal(WiseWebhookReceiptStatus.Applied, r.Status);
        Assert.Equal(WiseTestHarness.KoreNetTransferId, r.CorrelationId);
        var envelope = Assert.IsType<WiseWebhookEnvelope>(Assert.Single(_h.Bus.Economic).Message);
        Assert.Equal(WiseTestHarness.KoreNetTransferId, envelope.CorrelationId);
        Assert.Equal($"wise_webhook_receipt:{r.Id}", envelope.EvidenceRef);
    }

    // ── T07 Idempotency / T11 Replay protection ────────────────────────────

    [Fact]
    public async Task WISE_T07_T11_RedeliveredEvent_IsStoredOnce_AndPublishedOnce()
    {
        var body = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        var first = await _h.DeliverAsync(body, deliveryId: "d-1");
        var retry = await _h.DeliverAsync(body, deliveryId: "d-2");
        var replay = await _h.DeliverAsync(body, deliveryId: "d-1");

        Assert.All(new[] { first, retry, replay }, r => Assert.Equal(200, r.StatusCode));
        Assert.False(WiseTestHarness.Duplicate(first));
        Assert.True(WiseTestHarness.Duplicate(retry));
        Assert.True(WiseTestHarness.Duplicate(replay));

        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        Assert.Single(_h.Store.Rows);
        Assert.Single(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T11_ReusedDeliveryId_WithDifferentBody_IsQuarantined_NotSilentlyDropped()
    {
        var first = await _h.DeliverAsync(WiseTestHarness.TransferStateChange("processing"), deliveryId: "d-9");
        var reused = await _h.DeliverAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent"), deliveryId: "d-9");
        Assert.False(WiseTestHarness.Duplicate(first));
        Assert.False(WiseTestHarness.Duplicate(reused));

        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        await _h.Worker().DrainOnceAsync(CancellationToken.None);

        Assert.Equal(2, _h.Store.Rows.Count);
        var conflict = _h.Store.Rows.Values.Single(r => r.ProviderStatus == "outgoing_payment_sent");
        Assert.Equal(WiseWebhookReceiptStatus.Quarantined, conflict.Status);
        Assert.Equal("DELIVERY_ID_CONFLICT", conflict.StatusReason);
        Assert.Single(_h.Bus.Economic);
        Assert.Single(_h.Bus.Exceptions);
    }

    [Fact]
    public async Task WISE_T07_ConcurrentDeliveries_ProduceOneReceipt()
    {
        var body = WiseTestHarness.TransferStateChange("processing");
        var results = await Task.WhenAll(Enumerable.Range(0, 16).Select(_ => _h.DeliverAsync(body)));
        Assert.All(results, r => Assert.Equal(200, r.StatusCode));
        Assert.Equal(1, results.Count(r => !WiseTestHarness.Duplicate(r)));
        Assert.Single(_h.Store.Rows);
    }

    // ── T08 Authenticated acceptance + durable receipt before 2xx ──────────

    [Fact]
    public async Task WISE_T08_ValidSignature_IsStoredBefore200_AndNotProcessedInline()
    {
        var body = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        var result = await _h.DeliverAsync(body, deliveryId: "delivery-123");

        Assert.Equal(200, result.StatusCode);
        var stored = _h.Store.Single();
        Assert.True(stored.SignatureVerified);
        Assert.Equal("delivery-123", stored.DeliveryId);
        Assert.Equal(Sha(body), stored.PayloadSha256);
        Assert.Equal(Encoding.UTF8.GetString(body), stored.RawBody);
        Assert.Equal("transfers#state-change", stored.EventType);
        Assert.Equal(WiseWebhookReceiptStatus.Received, stored.Status);
        Assert.Empty(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T08_StoreUnavailable_Returns503_SoWiseRetries()
    {
        _h.Store.FailWrites = true;
        var result = await _h.DeliverAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent"));
        Assert.Equal(503, result.StatusCode);
    }

    // ── T09 Status / finality: no premature FINAL ──────────────────────────

    [Theory]
    [InlineData("incoming_payment_waiting", "SUBMITTED")]
    [InlineData("processing", "ACCEPTED")]
    [InlineData("funds_converted", "ACCEPTED")]
    [InlineData("outgoing_payment_sent", "SETTLEMENT_PENDING")]
    [InlineData("funds_refunded", "RETURNED")]
    [InlineData("bounced_back", "RETURNED")]
    public void WISE_T09_WiseStates_NeverMapPastSettlementPending(string wiseState, string expected)
    {
        Assert.Equal(expected, WiseTransferStateMap.ToTargetState(wiseState));
    }

    [Theory]
    [InlineData("outgoing_payment_sent")]
    [InlineData("completed")]
    [InlineData("funds_converted")]
    public async Task WISE_T09_NoWebhook_YieldsFinalOrSpendable(string wiseState)
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange(wiseState));
        Assert.DoesNotContain(r.TargetState, new[] { "EXTERNAL_FINALITY", "LEDGER_POSTED", "RECONCILED", "FINAL", "SPENDABLE" });
    }

    [Fact]
    public async Task WISE_T09_UnmappedProviderState_IsHeldForProviderQuery()
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("some_future_state"));
        Assert.Equal(WiseWebhookReceiptStatus.HeldForProviderQuery, r.Status);
        Assert.Empty(_h.Bus.Economic);
    }

    // ── T10 Reconciliation: FINAL invariant ────────────────────────────────

    [Theory]
    [InlineData(true, true, "0.00", true)]
    [InlineData(true, true, "0", true)]
    [InlineData(true, true, "0.01", false)]
    [InlineData(true, true, "-0.01", false)]
    [InlineData(true, true, null, false)]
    [InlineData(false, true, "0.00", false)]
    [InlineData(true, false, "0.00", false)]
    public void WISE_T10_FinalRequiresFinalityLedgerAndZeroVariance(bool external, bool ledger, string? variance, bool final)
    {
        var evidence = new SettlementFinalityEvidence(external, ledger, variance is null ? null : decimal.Parse(variance, CultureInfo.InvariantCulture));
        Assert.Equal(final, evidence.IsFinal);
    }

    [Theory]
    [InlineData(true, 1_000_000, "VISIBLE")]
    [InlineData(true, 0, "PENDING")]
    [InlineData(false, 1_000_000, "PENDING")]
    public void WISE_T10_PositiveBalanceAlone_IsNeverSpendable(bool balanceRead, decimal balance, string expected)
    {
        Assert.Equal(expected, WiseFundsVisibility.ApoState(balanceRead, balance, SettlementFinalityEvidence.None));
    }

    [Fact]
    public void WISE_T10_BalanceWithFullEvidence_IsSpendable()
    {
        Assert.Equal("SPENDABLE", WiseFundsVisibility.ApoState(true, 10m, new SettlementFinalityEvidence(true, true, 0.00m)));
    }

    [Fact]
    public async Task WISE_T10_BalanceCredit_IsPublishedAsObservationOnly()
    {
        var r = await DeliverAndDrainAsync(WiseTestHarness.BalanceCredit(125.50m));
        Assert.Equal(WiseWebhookReceiptStatus.Applied, r.Status);
        Assert.Null(r.TargetState);
        var envelope = Assert.IsType<WiseWebhookEnvelope>(Assert.Single(_h.Bus.Economic).Message);
        Assert.Equal("wise.balance.credit", _h.Bus.Economic[0].Topic);
        Assert.Equal(125.50m, envelope.Amount);
        Assert.Equal("GBP", envelope.Currency);
        Assert.Null(envelope.TargetState);
    }

    // ── T11 Replay protection / authenticity ───────────────────────────────

    [Fact]
    public async Task WISE_T11_MissingSignature_IsRejected_AndNotStored()
    {
        var result = await _h.Ingress().ReceiveAsync(WiseTestHarness.TransferStateChange("processing"), null, "d", false);
        Assert.Equal(401, result.StatusCode);
        Assert.Empty(_h.Store.Rows);
    }

    [Fact]
    public async Task WISE_T11_SignatureFromOtherKey_IsRejected()
    {
        using var attacker = RSA.Create(2048);
        var body = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        var result = await _h.DeliverAsync(body, signature: _h.Sign(body, attacker));
        Assert.Equal(401, result.StatusCode);
        Assert.Empty(_h.Store.Rows);
        Assert.Contains(_h.Audit.Entries, e => e.Action == "WiseWebhookSignatureRejected");
    }

    [Fact]
    public async Task WISE_T11_TamperedBody_IsRejected()
    {
        var body = WiseTestHarness.TransferStateChange("processing");
        var signature = _h.Sign(body);
        var tampered = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        Assert.Equal(401, (await _h.DeliverAsync(tampered, signature: signature)).StatusCode);
    }

    [Theory]
    [InlineData("not-base64!!")]
    [InlineData("")]
    [InlineData("AAAA")]
    public async Task WISE_T11_GarbageSignature_IsRejected(string signature)
    {
        var result = await _h.Ingress().ReceiveAsync(WiseTestHarness.TransferStateChange("processing"), signature, "d", false);
        Assert.Equal(401, result.StatusCode);
    }

    [Fact]
    public async Task WISE_T11_HmacSharedSecretSignature_IsNoLongerAccepted()
    {
        var body = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("legacy-shared-secret"));
        var legacy = Convert.ToBase64String(hmac.ComputeHash(body));
        _h.Settings["Wise:WebhookSecret"] = "legacy-shared-secret";
        _h.Settings["Wise:DisableSignatureValidation"] = "true";
        Assert.Equal(401, (await _h.DeliverAsync(body, signature: legacy)).StatusCode);
    }

    [Fact]
    public async Task WISE_T11_NoPublicKeyConfigured_Returns503_EvenWithBypassFlag()
    {
        _h.Settings.Remove("Wise:WebhookPublicKeyPem");
        _h.Settings["Wise:DisableSignatureValidation"] = "true";
        var result = await _h.Ingress().ReceiveAsync(WiseTestHarness.TransferStateChange("processing"), null, "d", false);
        Assert.Equal(503, result.StatusCode);
        Assert.Empty(_h.Store.Rows);
    }

    [Fact]
    public async Task WISE_T11_KeyRotation_AcceptsActiveAndNextKeys_Only()
    {
        using var next = RSA.Create(2048);
        using var retired = RSA.Create(2048);
        _h.Settings["Wise:WebhookPublicKeyPemNext"] = next.ExportSubjectPublicKeyInfoPem();

        var a = WiseTestHarness.TransferStateChange("processing", sentAt: "2026-11-17T10:00:01Z");
        var b = WiseTestHarness.TransferStateChange("processing", sentAt: "2026-11-17T10:00:02Z");
        var c = WiseTestHarness.TransferStateChange("processing", sentAt: "2026-11-17T10:00:03Z");

        Assert.Equal(200, (await _h.DeliverAsync(a)).StatusCode);
        Assert.Equal(200, (await _h.DeliverAsync(b, signature: _h.Sign(b, next))).StatusCode);
        Assert.Equal(401, (await _h.DeliverAsync(c, signature: _h.Sign(c, retired))).StatusCode);
    }

    // ── T12 Failure / recovery: deterministic outcomes ─────────────────────

    [Fact]
    public async Task WISE_T12_OutOfOrderEvent_IsHeld_NotApplied()
    {
        await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent", occurredAt: "2026-11-17T10:05:00Z"));
        var older = await DeliverAndDrainAsync(WiseTestHarness.TransferStateChange("processing", occurredAt: "2026-11-17T10:00:00Z"));
        Assert.Equal(WiseWebhookReceiptStatus.HeldOutOfOrder, older.Status);
        Assert.Single(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T12_RepublishAfterCompletionFailure_ReusesStableBrokerMessageId()
    {
        await _h.DeliverAsync(WiseTestHarness.TransferStateChange("processing"), deliveryId: "d-stable");
        _h.Store.CompleteFailuresRemaining = 1;

        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        await _h.Worker().DrainOnceAsync(CancellationToken.None);

        Assert.Equal(WiseWebhookReceiptStatus.Applied, _h.Store.Single().Status);
        Assert.Equal(2, _h.Bus.Economic.Count);
        Assert.Equal(2, _h.Bus.MessageIds.Count);
        Assert.All(_h.Bus.MessageIds, id => Assert.Equal("wise:d-stable", id));
    }

    [Fact]
    public async Task WISE_T12_ExceptionEvents_UseStablePerReceiptBrokerMessageId()
    {
        await _h.DeliverAsync(Encoding.UTF8.GetBytes("{not json"));
        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        Assert.Equal($"wise-exception:{_h.Store.Single().Id:N}", Assert.Single(_h.Bus.MessageIds));
    }

    [Fact]
    public async Task WISE_T12_SameTransfer_IsNeverClaimedTwiceConcurrently()
    {
        await _h.DeliverAsync(WiseTestHarness.TransferStateChange("processing", occurredAt: "2026-11-17T10:00:00Z"));
        await _h.DeliverAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent", occurredAt: "2026-11-17T10:05:00Z"));

        var replicaA = await _h.Store.ClaimPendingAsync(20, TimeSpan.FromMinutes(5));
        var replicaB = await _h.Store.ClaimPendingAsync(20, TimeSpan.FromMinutes(5));

        Assert.Single(replicaA);
        Assert.Empty(replicaB);
    }

    [Fact]
    public async Task WISE_T12_PublishOutage_IsRetried_WithoutDuplicateEffect()
    {
        _h.Bus.FailuresRemaining = 2;
        var body = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        Assert.Equal(200, (await _h.DeliverAsync(body)).StatusCode);

        for (var i = 0; i < 4; i++) await _h.Worker().DrainOnceAsync(CancellationToken.None);

        var r = _h.Store.Single();
        Assert.Equal(WiseWebhookReceiptStatus.Applied, r.Status);
        Assert.Equal(3, r.Attempts);
        Assert.Single(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T12_PersistentOutage_EndsFailed_NotApplied()
    {
        _h.Bus.FailuresRemaining = int.MaxValue;
        await _h.DeliverAsync(WiseTestHarness.TransferStateChange("outgoing_payment_sent"));
        for (var i = 0; i < WiseWebhookProcessingWorker.MaxAttempts + 2; i++)
            await _h.Worker().DrainOnceAsync(CancellationToken.None);
        Assert.Equal(WiseWebhookReceiptStatus.Failed, _h.Store.Single().Status);
        Assert.Empty(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T12_SignedMalformedJson_IsStoredQuarantined_AndAcknowledged()
    {
        var body = Encoding.UTF8.GetBytes("{not json");
        var result = await _h.DeliverAsync(body);
        Assert.Equal(200, result.StatusCode);
        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        Assert.Equal(WiseWebhookReceiptStatus.Quarantined, _h.Store.Single().Status);
        Assert.Equal("MALFORMED_JSON", _h.Store.Single().StatusReason);
        Assert.Empty(_h.Bus.Economic);
        Assert.Single(_h.Bus.Exceptions);
    }

    [Fact]
    public async Task WISE_T12_UnsupportedEventType_IsQuarantined()
    {
        var body = Encoding.UTF8.GetBytes(Encoding.UTF8.GetString(WiseTestHarness.TransferStateChange("processing"))
            .Replace("transfers#state-change", "profiles#verification-state-change"));
        var r = await DeliverAndDrainAsync(body);
        Assert.Equal("UNSUPPORTED_EVENT_TYPE", r.StatusReason);
        Assert.Empty(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T11_UnsignedTestHeader_CannotSuppressARealEvent()
    {
        var body = WiseTestHarness.TransferStateChange("outgoing_payment_sent");
        Assert.Equal(200, (await _h.DeliverAsync(body, test: true)).StatusCode);
        Assert.True(WiseTestHarness.Duplicate(await _h.DeliverAsync(body)));
        await _h.Worker().DrainOnceAsync(CancellationToken.None);
        var r = _h.Store.Single();
        Assert.True(r.IsTest);
        Assert.Equal(WiseWebhookReceiptStatus.Applied, r.Status);
        Assert.Single(_h.Bus.Economic);
    }

    [Fact]
    public async Task WISE_T12_OversizedBody_IsRejected()
    {
        var body = new byte[WiseWebhookIngress.MaxBodyBytes + 1];
        Assert.Equal(413, (await _h.DeliverAsync(body)).StatusCode);
    }

    // ── Logging hygiene ────────────────────────────────────────────────────

    [Fact]
    public async Task Logs_AndAudit_CarryNoSignatureKeyOrCardData()
    {
        const string pan = "4111111111111111";
        var body = Encoding.UTF8.GetBytes(Encoding.UTF8.GetString(WiseTestHarness.BalanceCredit(1m))
            .Replace("\"transaction_type\"", $"\"card_number\":\"{pan}\",\"cvv\":\"123\",\"transaction_type\""));
        var signature = _h.Sign(body);
        await _h.DeliverAsync(body, signature: signature);
        using var attacker = RSA.Create(2048);
        await _h.DeliverAsync(body, signature: _h.Sign(body, attacker));
        _h.Settings["WiseBusiness:ProfileId"] = "other";
        await _h.Worker().DrainOnceAsync(CancellationToken.None);

        var emitted = string.Join("\n", _h.Logs.Lines.Concat(_h.Audit.Entries.Select(e => e.Json)));
        Assert.NotEmpty(_h.Audit.Entries);
        Assert.DoesNotContain(pan, emitted);
        Assert.DoesNotContain("\"cvv\"", emitted);
        Assert.DoesNotContain(signature, emitted);
        Assert.DoesNotContain("PUBLIC KEY", emitted);
        Assert.DoesNotContain("PRIVATE KEY", emitted);
    }
}
