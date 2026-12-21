using System.Net;
using FluentAssertions;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Feeds;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Onboarding;
using KoreNet.Ksscp.Persistence;
using KoreNet.Ksscp.Registry;
using KoreNet.Ksscp.Status;
using KoreNet.Ksscp.Transports;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public class Wave5Tests : IClassFixture<KsscpFixture>
{
    private readonly KsscpFixture _f;
    public Wave5Tests(KsscpFixture f) => _f = f;

    // --- Persistence ---------------------------------------------------------

    [Fact]
    public async Task Json_file_registry_persists_across_instances()
    {
        var dir = Path.Combine(Path.GetTempPath(), $"ksscp-{Guid.NewGuid():N}");
        try
        {
            var events = new InMemoryKsscpEventSink();
            var reg1 = new JsonFileKsscpRegistry<NodeIdentity>("node", dir, events);
            await reg1.PutAsync("N-1", KsscpFixture.BankNode(), "c1");

            var reg2 = new JsonFileKsscpRegistry<NodeIdentity>("node", dir, events);
            (await reg2.GetAsync("N-1")).Should().NotBeNull();
            (await reg2.ListAsync()).Should().HaveCount(1);
        }
        finally
        {
            Directory.Delete(dir, recursive: true);
        }
    }

    [Fact]
    public async Task Registry_factory_builds_durable_registry_set()
    {
        var dir = Path.Combine(Path.GetTempPath(), $"ksscp-{Guid.NewGuid():N}");
        try
        {
            var events = new InMemoryKsscpEventSink();
            var registries = new KsscpRegistries(events, new JsonFileKsscpRegistryFactory(dir));
            await registries.Mandate.PutAsync("M-9",
                KsscpFixture.BankMandate("M-9", "BANK-ZA-01", "payments"), "c");

            // Reload through a second registries set — the file store is shared.
            var reloaded = new KsscpRegistries(events, new JsonFileKsscpRegistryFactory(dir));
            (await reloaded.Mandate.GetAsync("M-9")).Should().NotBeNull();
            File.Exists(Path.Combine(dir, "mandate.json")).Should().BeTrue();
        }
        finally
        {
            Directory.Delete(dir, recursive: true);
        }
    }

    // --- Transports ------------------------------------------------------------

    [Fact]
    public async Task Webhook_transport_signs_and_posts_envelope()
    {
        HttpRequestMessage? captured = null;
        var handler = new StubHandler(req =>
        {
            captured = req;
            return new HttpResponseMessage(HttpStatusCode.Accepted);
        });
        var transport = new WebhookMonetaryTransport(
            new HttpClient(handler), new Uri("https://bank.example/ingress"),
            "test-key"u8.ToArray());

        var envelope = Wave234Envelope();
        var receipt = await transport.SendAsync(envelope);

        captured.Should().NotBeNull();
        captured!.Headers.GetValues("X-Kore-Signature").Should().NotBeEmpty();
        captured.Headers.GetValues("X-Kore-Envelope-Id").Should().Contain(envelope.EnvelopeId);
        receipt.Transport.Should().Be("webhook");
        receipt.Reference.Should().Contain(envelope.EnvelopeId);
    }

    [Fact]
    public async Task Webhook_transport_throws_on_rejection()
    {
        var handler = new StubHandler(_ => new HttpResponseMessage(HttpStatusCode.Forbidden)
        {
            Content = new StringContent("denied")
        });
        var transport = new WebhookMonetaryTransport(
            new HttpClient(handler), new Uri("https://bank.example/ingress"),
            "test-key"u8.ToArray());

        var act = () => transport.SendAsync(Wave234Envelope());
        await act.Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public async Task Servicebus_transport_sets_authority_properties()
    {
        var sender = new FakeSender();
        var transport = new ServiceBusMonetaryTransport(sender);
        var envelope = Wave234Envelope();

        var receipt = await transport.SendAsync(envelope);

        sender.LastProps.Should().NotBeNull();
        sender.LastProps!["koreId"].Should().Be(envelope.KoreId);
        sender.LastProps["mandateId"].Should().Be(envelope.MandateId);
        sender.LastProps["payloadHash"].Should().Be(envelope.PayloadHash);
        receipt.Transport.Should().Be("servicebus");
        receipt.Reference.Should().Be("SEQ-1");
    }

    private sealed class FakeSender : IServiceBusMessageSender
    {
        public IDictionary<string, object>? LastProps;
        public Task<string> SendAsync(string payloadJson,
            IDictionary<string, object> applicationProperties, CancellationToken ct = default)
        {
            LastProps = applicationProperties;
            return Task.FromResult("SEQ-1");
        }
    }

    private sealed class StubHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _respond;
        public StubHandler(Func<HttpRequestMessage, HttpResponseMessage> respond) => _respond = respond;
        protected override Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request, CancellationToken cancellationToken)
            => Task.FromResult(_respond(request));
    }

    private static MonetaryLayerEnvelope Wave234Envelope() => new()
    {
        EnvelopeId = "ENV-T1", KoreId = "KORE-T1", MandateId = "M-1",
        DelegationId = "D-1", SenderInstitution = "BANK-ZA-01",
        ReceiverInstitution = "KORENATION", SenderNode = "BANKNODE-01",
        ReceiverNode = "EDGE-1", SenderTenant = "t1", ReceiverTenant = "korenet",
        Jurisdiction = "ZA", MessageClass = MessageClass.Payment,
        InstructionType = "pacs.008", PayloadHash = "hash", Signature = "sig",
        CertificateThumbprint = "thumb", TrustAnchorId = "KORENATION-TRUST-ANCHOR-1"
    };

    // --- Statement feeds --------------------------------------------------------

    [Fact]
    public void Mt940_parser_extracts_ordered_entries()
    {
        const string mt940 =
            ":20:STAT-001\n" +
            ":25:ACC-ZA-9\n" +
            ":28C:1/1\n" +
            ":60F:C250101ZAR1000000,00\n" +
            ":61:2501020102C500000,00NTRFREF-INBOUND-1//BNK-REF-9\n" +
            ":86:Inbound settlement credit\n" +
            ":61:2501020102D200000,00NTRFREF-OUTBOUND-1//BNK-REF-10\n" +
            ":62F:C250102ZAR800000,00";

        var entries = Mt940StatementParser.Parse(mt940);

        entries.Should().HaveCount(2);
        entries[0].Direction.Should().Be("C");
        entries[0].Amount.Should().Be(500000.00m);
        entries[0].Reference.Should().Be("REF-INBOUND-1");
        entries[0].BankReference.Should().Be("BNK-REF-9");
        entries[0].Currency.Should().Be("ZAR");
        entries[1].Direction.Should().Be("D");
        // :86: attaches to the preceding :61: — the narrative belongs to entry 0.
        entries[0].Narrative.Should().Be("Inbound settlement credit");
        entries[1].Narrative.Should().BeNull();
    }

    [Fact]
    public void Mt940_parser_rejects_malformed_payload()
    {
        var act = () => Mt940StatementParser.Parse("garbage without tags");
        act.Should().Throw<FormatException>();
    }

    [Fact]
    public void Camt_parser_extracts_uetr_and_endtoend()
    {
        const string camt = """
            <?xml version="1.0"?>
            <Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">
              <BkToCstmrStmt><Stmt><Acct><Id><IBAN>ZA001234</IBAN></Id></Acct>
                <Ntry>
                  <Amt Ccy="ZAR">750000.00</Amt>
                  <CdtDbtInd>CRDT</CdtDbtInd>
                  <BookgDt><Dt>2025-01-02</Dt></BookgDt>
                  <NtryRef>NTRY-42</NtryRef>
                  <AcctSvcrRef>ASR-42</AcctSvcrRef>
                  <NtryDtls><TxDtls><Refs>
                    <EndToEndId>E2E-42</EndToEndId>
                    <UETR>4b9f5b7e-0000-4000-8000-000000000042</UETR>
                  </Refs></TxDtls></NtryDtls>
                </Ntry>
              </Stmt></BkToCstmrStmt>
            </Document>
            """;

        var entries = CamtStatementParser.Parse(camt);

        entries.Should().HaveCount(1);
        entries[0].Uetr.Should().Be("4b9f5b7e-0000-4000-8000-000000000042");
        entries[0].EndToEndId.Should().Be("E2E-42");
        entries[0].Amount.Should().Be(750000.00m);
        entries[0].Currency.Should().Be("ZAR");
    }

    [Fact]
    public async Task Feed_correlates_to_canonical_identity_and_submits_evidence()
    {
        var identity = _f.Get<ICanonicalTransactionIdentityService>();
        var ledger = _f.Get<LedgerTruthService>();
        var feeds = _f.Get<ITruthFeedService>();
        var graph = _f.Get<IFinalityEvidenceGraph>();
        var koreId = $"KORE-{Guid.NewGuid():N}";

        await identity.RegisterAsync(new CanonicalTransactionIdentity
        {
            KoreId = koreId, Uetr = "uetr-feed-1", EndToEndId = "E2E-42"
        }, KsscpFixture.Correlation());

        var results = await feeds.IngestStatementAsync(
            [new StatementEntry
            {
                Reference = "REF-1", EndToEndId = "E2E-42", Direction = "C", AccountIdentifier = "test-account",
                Amount = 750000m, Currency = "ZAR", SourceFormat = "camt"
            }],
            ledger,
            new TruthFeedContext
            {
                InstitutionId = "BANK-ZA-01", SourceSystem = "camt053-feed",
                AuthorityClass = EvidenceClass.B, Jurisdiction = "ZA"
            },
            KsscpFixture.Correlation());

        results.Should().ContainSingle();
        results[0].Correlated.Should().BeTrue();
        results[0].KoreId.Should().Be(koreId);

        var chain = await graph.GetChainAsync(koreId);
        chain.Should().ContainSingle(e => e.Dimension == TruthDimension.CorePosting);
        chain.Single().AuthorityClass.Should().Be(EvidenceClass.H);
        chain.Single().Accounts.Should().Be("test-account");
    }

    [Fact]
    public async Task Uncorrelated_feed_entries_are_returned_not_guessed()
    {
        var feeds = _f.Get<ITruthFeedService>();
        var ledger = _f.Get<LedgerTruthService>();

        var results = await feeds.IngestStatementAsync(
            [new StatementEntry
            {
                Reference = "NO-MATCH", Direction = "C", Amount = 1m,
                SourceFormat = "MT940"
            }],
            ledger,
            new TruthFeedContext
            {
                InstitutionId = "BANK-ZA-01", SourceSystem = "mt940-feed",
                AuthorityClass = EvidenceClass.B, Jurisdiction = "ZA"
            },
            KsscpFixture.Correlation());

        results[0].Correlated.Should().BeFalse();
        results[0].KoreId.Should().BeNull();
    }

    [Fact]
    public async Task Conflicting_feed_identifiers_are_not_correlated()
    {
        var identity = _f.Get<ICanonicalTransactionIdentityService>();
        var feeds = _f.Get<ITruthFeedService>();
        var ledger = _f.Get<LedgerTruthService>();
        var a = Guid.NewGuid().ToString();
        var b = Guid.NewGuid().ToString();
        await identity.RegisterAsync(new CanonicalTransactionIdentity
        {
            KoreId = "KORE-" + a, Uetr = a
        }, KsscpFixture.Correlation());
        await identity.RegisterAsync(new CanonicalTransactionIdentity
        {
            KoreId = "KORE-" + b, EndToEndId = b
        }, KsscpFixture.Correlation());

        var results = await feeds.IngestStatementAsync(
            [new StatementEntry
            {
                Reference = "REF-" + a, Uetr = a, EndToEndId = b,
                Direction = "C", Amount = 1m
            }], ledger, new TruthFeedContext
            {
                InstitutionId = "BANK-ZA-01", SourceSystem = "offline-test",
                AuthorityClass = EvidenceClass.B, Jurisdiction = "ZA"
            }, KsscpFixture.Correlation());

        results.Single().Correlated.Should().BeFalse();
        results.Single().EvidenceId.Should().BeNull();
    }

    // --- Pairing manifest + command center ----------------------------------------

    [Fact]
    public void Pairing_manifest_round_trips_to_guard_format()
    {
        var pairing = new NodePairingIdentity
        {
            PairingId = "P-9", BankNodeId = "BN-1", EdgeNodeId = "EN-1",
            BankTenantId = "t-bank", KoreTenantId = "korenet",
            TrustAnchorId = "KORENATION-TRUST-ANCHOR-1",
            MandateId = "M-9", DelegationId = "D-9",
            PairingCertificate = "thumb-9",
            AllowedOperations = new HashSet<string> { "payment_receive" },
            AllowedCommunicationScopes = new HashSet<string> { "ops", "treasury" },
            Jurisdiction = "ZA",
            ExpiresAt = DateTimeOffset.UtcNow.AddDays(30)
        };

        var json = PairingManifestExporter.Serialize(pairing);
        var manifest = PairingManifestExporter.Deserialize(json);

        manifest.PairingId.Should().Be("P-9");
        manifest.AllowedOperations.Should().Contain("payment_receive");
        manifest.AllowedCommunicationScopes.Should().Contain("treasury");
        manifest.RevocationState.Should().Be("Active");
    }

    [Fact]
    public async Task Command_center_reports_live_counts_and_finality_states()
    {
        var reg = _f.Get<KsscpRegistries>();
        var corr = KsscpFixture.Correlation();
        await reg.Mandate.PutAsync($"M-{Guid.NewGuid():N}",
            KsscpFixture.BankMandate($"M-{Guid.NewGuid():N}", "BANK-ZA-01", "payments"), corr);

        var graph = _f.Get<IFinalityEvidenceGraph>();
        var koreId = $"KORE-{Guid.NewGuid():N}";
        await graph.AppendAsync(
            KsscpFixture.Evidence(koreId, TruthDimension.Debit, EvidenceClass.B), corr);

        var cc = _f.Get<IKsscpCommandCenter>();
        var snap = await cc.SnapshotAsync();

        snap.RegistryCounts["institutions"].Should().BeGreaterThanOrEqualTo(0);
        snap.EffectiveMandates.Should().BeGreaterThanOrEqualTo(1);
        snap.FinalityStates.Should().Contain(r => r.KoreId == koreId);
        snap.FinalityStates.First(r => r.KoreId == koreId)
            .EligibleState.Should().NotBe(OmegaFinalityState.IrrevocablyFinal);
    }
}
