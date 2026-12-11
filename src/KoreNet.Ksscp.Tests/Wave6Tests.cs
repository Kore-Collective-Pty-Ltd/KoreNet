using FluentAssertions;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Feeds;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Onboarding;
using KoreNet.Ksscp.Transports;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public class Wave6Tests : IClassFixture<KsscpFixture>
{
    private readonly KsscpFixture _f;
    public Wave6Tests(KsscpFixture f) => _f = f;

    private static PairingManifest Manifest(DateTimeOffset? expires = null,
        string[]? commScopes = null, string[]? ops = null) => new()
    {
        PairingId = "P-1", BankNodeId = "BN-1", EdgeNodeId = "EN-1",
        BankTenantId = "t-bank", KoreTenantId = "korenet",
        TrustAnchorId = "KORENATION-TRUST-ANCHOR-1",
        MandateId = "M-1", DelegationId = "D-1", PairingCertificate = "thumb",
        AllowedOperations = (ops ?? ["payment_receive"]).ToHashSet(),
        AllowedMessageTypes = new HashSet<string>(),
        AllowedLedgerScopes = new HashSet<string>(),
        AllowedSettlementScopes = new HashSet<string>(),
        AllowedCommunicationScopes = (commScopes ?? ["ops"]).ToHashSet(),
        Jurisdiction = "ZA",
        IssuedAt = DateTimeOffset.UtcNow.AddDays(-1),
        ExpiresAt = expires ?? DateTimeOffset.UtcNow.AddDays(30)
    };

    // --- Manifest pairing evaluator (sidecar/shared guard semantics) -----------

    [Fact]
    public void Evaluator_denies_treasury_when_unpaired()
    {
        var d = ManifestPairingEvaluator.Check(null, false, "BN-1", messageClass: "PAYMENT");
        d.Allowed.Should().BeFalse();
        d.Reason.Should().Contain("NO_ACTIVE_PAIRING");
    }

    [Fact]
    public void Evaluator_unpaired_observation_flows_untrusted()
    {
        var d = ManifestPairingEvaluator.Check(null, false, "BN-1", operation: "payment_receive");
        d.Allowed.Should().BeTrue();
        d.Trusted.Should().BeFalse();
    }

    [Fact]
    public void Evaluator_denies_foreign_node_and_foreign_claim()
    {
        var m = Manifest();
        ManifestPairingEvaluator.Check(m, false, "BN-OTHER").Allowed.Should().BeFalse();
        ManifestPairingEvaluator.Check(m, false, "BN-1", claimedPairingId: "P-OTHER").Allowed.Should().BeFalse();
    }

    [Fact]
    public void Evaluator_denies_undelegated_operation_and_scope()
    {
        var m = Manifest();
        ManifestPairingEvaluator.Check(m, false, "BN-1", operation: "settlement_request").Allowed.Should().BeFalse();
        ManifestPairingEvaluator.Check(m, false, "BN-1", messageClass: "TREASURY").Allowed.Should().BeFalse();
        ManifestPairingEvaluator.Check(m, false, "BN-1", messageClass: "OPS").Allowed.Should().BeTrue();
    }

    [Fact]
    public void Evaluator_treats_expired_and_invalid_as_unpaired()
    {
        var expired = Manifest(expires: DateTimeOffset.UtcNow.AddDays(-1));
        ManifestPairingEvaluator.Check(expired, false, "BN-1", operation: "payment_receive").Trusted.Should().BeFalse();
        ManifestPairingEvaluator.Check(null, manifestInvalid: true, "BN-1", messageClass: "SETTLEMENT").Allowed.Should().BeFalse();
    }

    [Fact]
    public void Evaluator_treats_revoked_manifest_as_unpaired()
    {
        var revoked = Manifest() with { RevocationState = "Revoked" };
        ManifestPairingEvaluator.State(revoked, false, DateTimeOffset.UtcNow).Should().Be("revoked");
        var treasury = ManifestPairingEvaluator.Check(revoked, false, "BN-1", messageClass: "PAYMENT");
        treasury.Allowed.Should().BeFalse();
        var observation = ManifestPairingEvaluator.Check(revoked, false, "BN-1", operation: "payment_receive");
        observation.Allowed.Should().BeTrue();
        observation.Trusted.Should().BeFalse();
    }

    [Fact]
    public void Evaluator_grants_in_scope()
    {
        var m = Manifest(commScopes: ["ops", "treasury"]);
        var d = ManifestPairingEvaluator.Check(m, false, "BN-1",
            claimedPairingId: "P-1", operation: "payment_receive", messageClass: "PAYMENT");
        d.Allowed.Should().BeTrue();
        d.Trusted.Should().BeTrue();
    }

    // --- Directory statement feed source ---------------------------------------

    [Fact]
    public async Task Feed_source_parses_files_submits_and_archives()
    {
        var dir = Path.Combine(Path.GetTempPath(), $"feed-{Guid.NewGuid():N}");
        Directory.CreateDirectory(dir);
        try
        {
            var identity = _f.Get<ICanonicalTransactionIdentityService>();
            var koreId = $"KORE-{Guid.NewGuid():N}";
            await identity.RegisterAsync(new CanonicalTransactionIdentity
            {
                KoreId = koreId, EndToEndId = "REF-INBOUND-1"
            }, KsscpFixture.Correlation());

            var mt940 =
                ":20:STAT-1\n:25:ACC-1\n:60F:C250101ZAR1000,00\n" +
                ":61:2501020102C500,00NTRFREF-INBOUND-1//BREF-1\n" +
                ":86:Inbound\n:62F:C250102ZAR1500,00\n";
            File.WriteAllText(Path.Combine(dir, "drop1.mta"), mt940);
            File.WriteAllText(Path.Combine(dir, "broken.mta"), "not a statement");
            File.WriteAllText(Path.Combine(dir, "uncorrelated.mta"), mt940.Replace("REF-INBOUND-1", "UNKNOWN-REF"));

            var source = new DirectoryStatementFeedSource(
                dir, _f.Get<LedgerTruthService>(), _f.Get<ITruthFeedService>(),
                new TruthFeedContext
                {
                    InstitutionId = "BANK-ZA-01", SourceSystem = "test-drop",
                    AuthorityClass = EvidenceClass.B, Jurisdiction = "ZA"
                });

            var result = await source.SweepOnceAsync(KsscpFixture.Correlation());

            result.FilesProcessed.Should().Be(2);            // correlated + uncorrelated parse OK
            result.EntriesSubmitted.Should().Be(1);
            result.EntriesUncorrelated.Should().Be(1);
            result.FailedFiles.Should().ContainSingle(f => f.StartsWith("broken"));
            Directory.EnumerateFiles(dir, "*.mta").Should().BeEmpty();
            Directory.EnumerateFiles(Path.Combine(dir, "archive")).Should().HaveCount(2);
            Directory.EnumerateFiles(Path.Combine(dir, "failed")).Should().HaveCount(1);

            var chain = await _f.Get<IFinalityEvidenceGraph>().GetChainAsync(koreId);
            chain.Should().ContainSingle(e => e.Dimension == TruthDimension.CorePosting);
        }
        finally
        {
            Directory.Delete(dir, recursive: true);
        }
    }

    // --- Service Bus event sink -------------------------------------------------

    [Fact]
    public async Task Servicebus_event_sink_publishes_typed_envelope()
    {
        var sender = new CapturingSender();
        var sink = new ServiceBusKsscpEventSink(sender);

        await sink.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.ConstitutionPolicyRejected,
            CorrelationId = "corr-9",
            TimestampUtc = DateTimeOffset.UtcNow
        });

        sender.LastProps.Should().NotBeNull();
        sender.LastProps!["eventType"].Should().Be("KRPT.CONSTITUTION.POLICY_REJECTED");
        sender.LastProps["correlationId"].Should().Be("corr-9");
        sender.LastPayload.Should().Contain("KRPT.CONSTITUTION.POLICY_REJECTED");
    }

    // --- SFTP statement feed source ---------------------------------------------

    [Fact]
    public async Task Sftp_feed_source_pulls_parses_and_archives_remote_files()
    {
        var identity = _f.Get<ICanonicalTransactionIdentityService>();
        var koreId = $"KORE-{Guid.NewGuid():N}";
        await identity.RegisterAsync(new CanonicalTransactionIdentity
        {
            KoreId = koreId, EndToEndId = "REF-SFTP-1"
        }, KsscpFixture.Correlation());

        var mt940 =
            ":20:STAT-9\n:25:ACC-9\n:60F:C250101ZAR1000,00\n" +
            ":61:2501020102C500,00NTRFREF-SFTP-1//BREF-9\n" +
            ":86:Inbound\n:62F:C250102ZAR1500,00\n";

        var remote = new FakeSftpFileSystem();
        remote.Plant("/drop", "s1.mta", mt940);
        remote.Plant("/drop", "junk.mta", "not a statement");

        var source = new SftpStatementFeedSource(
            new SftpFeedConfig
            {
                Host = "sftp.bank.example", Username = "korenet",
                PrivateKeyPath = "unused", RemoteWatchDirectory = "/drop",
                BankId = "BANK-ZA-01"
            },
            remote, _f.Get<LedgerTruthService>(), _f.Get<ITruthFeedService>(),
            new TruthFeedContext
            {
                InstitutionId = "BANK-ZA-01", SourceSystem = "sftp",
                AuthorityClass = EvidenceClass.B, Jurisdiction = "ZA"
            });

        var result = await source.SweepOnceAsync(KsscpFixture.Correlation());

        remote.Connected.Should().BeTrue();
        result.FilesProcessed.Should().Be(1);
        result.EntriesSubmitted.Should().Be(1);
        result.FailedFiles.Should().ContainSingle(f => f.StartsWith("junk"));
        remote.ListFileNames("/drop").Should().BeEmpty();
        remote.ListFileNames("/drop/archive").Should().HaveCount(1);
        remote.ListFileNames("/drop/failed").Should().HaveCount(1);

        var chain = await _f.Get<IFinalityEvidenceGraph>().GetChainAsync(koreId);
        chain.Should().ContainSingle(e => e.Dimension == TruthDimension.CorePosting);
    }

    [Fact]
    public void Sftp_feed_source_refuses_self_referential_host()
    {
        var act = () => new SftpStatementFeedSource(
            new SftpFeedConfig
            {
                Host = "ksscp.korenet.svc", Username = "x",
                PrivateKeyPath = "unused", RemoteWatchDirectory = "/drop",
                BankId = "BANK-ZA-01"
            },
            _f.Get<LedgerTruthService>(), _f.Get<ITruthFeedService>(),
            new TruthFeedContext
            {
                InstitutionId = "B", SourceSystem = "s",
                AuthorityClass = EvidenceClass.B, Jurisdiction = "ZA"
            });
        act.Should().Throw<InvalidOperationException>();
    }

    // --- Feed binding catalog + orchestrator ------------------------------------

    [Fact]
    public void Feed_catalog_resolves_env_material_and_reports_pending()
    {
        var catalog = FeedBindingCatalog.Load(RepoFile("config/ksscp/feeds.v1.json"));
        catalog.Bindings.Should().HaveCountGreaterThan(40);

        var fnb = catalog.Bindings.Single(b => b.BankCode == "FNB");
        var resolved = FeedBindingResolver.Resolve(fnb, fnb.Channels[0]);
        resolved.State.Should().Be(FeedBindingState.PendingEndpoint);
        resolved.Detail.Should().Contain("KSSCP_FEED_FNB_SFTP_HOST");
    }

    [Fact]
    public async Task Feed_orchestrator_sweeps_active_directory_binding()
    {
        var dir = Path.Combine(Path.GetTempPath(), $"feedcat-{Guid.NewGuid():N}");
        var envName = $"KSSCP_TEST_DIR_{Guid.NewGuid():N}".Replace("-", "");
        Directory.CreateDirectory(dir);
        try
        {
            var koreId = $"KORE-{Guid.NewGuid():N}";
            await _f.Get<ICanonicalTransactionIdentityService>().RegisterAsync(
                new CanonicalTransactionIdentity { KoreId = koreId, EndToEndId = "REF-CAT-1" },
                KsscpFixture.Correlation());

            File.WriteAllText(Path.Combine(dir, "c1.mta"),
                ":20:S\n:25:A\n:60F:C250101ZAR100,00\n" +
                ":61:2501020102C50,00NTRFREF-CAT-1//B1\n:62F:C250102ZAR150,00\n");

            Environment.SetEnvironmentVariable(envName, dir);
            var catalog = new FeedBindingCatalog
            {
                Version = "t",
                Bindings =
                [
                    new FeedBinding
                    {
                        BankCode = "TBNK", BankName = "T", SwiftCode = "TBNKZAJJ",
                        Jurisdiction = "ZA", TruthDimension = "CorePosting",
                        AuthorityClass = "B", State = "PROVISIONED_AWAITING_ENDPOINT",
                        Channels = [new FeedChannelBinding
                        {
                            Type = "directory", DirEnv = envName
                        }]
                    },
                    new FeedBinding
                    {
                        BankCode = "NOENV", BankName = "N", SwiftCode = "NOENVZAJJ",
                        Jurisdiction = "ZA", TruthDimension = "CorePosting",
                        AuthorityClass = "B", State = "PROVISIONED_AWAITING_ENDPOINT",
                        Channels = [new FeedChannelBinding
                        {
                            Type = "directory", DirEnv = "KSSCP_DEFINITELY_UNSET"
                        }]
                    }
                ]
            };

            var orch = new FeedSweepOrchestrator(catalog,
                _f.Get<ITruthFeedService>(),
                [_f.Get<LedgerTruthService>()]);

            var report = await orch.SweepAllAsync(KsscpFixture.Correlation());
            report.ActiveBindings.Should().Be(1);
            report.PendingBindings.Should().Be(1);
            report.EntriesSubmitted.Should().Be(1);

            var single = await orch.SweepAllAsync(KsscpFixture.Correlation(), "TBNK");
            single.Results.Should().ContainSingle(r => r.BankCode == "TBNK");
        }
        finally
        {
            Environment.SetEnvironmentVariable(envName, null);
            Directory.Delete(dir, recursive: true);
        }
    }

    private static string RepoFile(string relative)
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, relative)))
            dir = dir.Parent;
        return Path.Combine(dir!.FullName, relative);
    }

    private sealed class FakeSftpFileSystem : ISftpFileSystem
    {
        private readonly Dictionary<string, string> _files = new();
        public bool Connected;

        public void Plant(string dir, string name, string content)
            => _files[$"{dir.TrimEnd('/')}/{name}"] = content;

        public void Connect() => Connected = true;

        public IReadOnlyList<string> ListFileNames(string directory)
        {
            var prefix = directory.TrimEnd('/') + "/";
            return _files.Keys
                .Where(k => k.StartsWith(prefix) && !k[prefix.Length..].Contains('/'))
                .Select(k => k[prefix.Length..])
                .ToList();
        }

        public void DownloadFile(string remotePath, Stream output)
        {
            var bytes = System.Text.Encoding.UTF8.GetBytes(_files[remotePath]);
            output.Write(bytes, 0, bytes.Length);
        }

        public bool Exists(string remotePath)
            => _files.Keys.Any(k => k.StartsWith(remotePath.TrimEnd('/') + "/"))
               || remotePath == "/" || remotePath.Contains('/');

        public void CreateDirectory(string remotePath) { }

        public void RenameFile(string sourcePath, string targetPath)
        {
            _files[targetPath] = _files[sourcePath];
            _files.Remove(sourcePath);
        }
    }

    private sealed class CapturingSender : IServiceBusMessageSender
    {
        public string? LastPayload;
        public IDictionary<string, object>? LastProps;
        public Task<string> SendAsync(string payloadJson,
            IDictionary<string, object> applicationProperties, CancellationToken ct = default)
        {
            LastPayload = payloadJson;
            LastProps = applicationProperties;
            return Task.FromResult("SEQ-9");
        }
    }
}
