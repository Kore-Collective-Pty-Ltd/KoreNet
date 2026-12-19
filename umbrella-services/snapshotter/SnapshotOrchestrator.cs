using System.Text.Json.Nodes;

namespace UmbrellaSnapshotter;

public sealed class SnapshotOrchestrator(
    IConfiguration configuration,
    KubernetesSnapshotSource kubernetesSource,
    SqlSnapshotSource sqlSource,
    OperationalProbeSource probeSource,
    KeyVaultSnapshotSigner signer,
    SnapshotPersister persister,
    ServiceBusAuditPublisher auditPublisher,
    SnapshotRuntimeState runtimeState)
{
    private readonly SemaphoreSlim _cycleGate = new(1, 1);

    public async Task<SnapshotCycleResult> ExecuteAsync(string mode, CancellationToken cancellationToken)
    {
        await _cycleGate.WaitAsync(cancellationToken);
        var correlationId = Guid.NewGuid().ToString("D");
        var snapshotId = "umbra-" + DateTimeOffset.UtcNow.ToString("yyyyMMddHHmmss") + "-" + Guid.NewGuid().ToString("N")[..12];
        try
        {
            StructuredAudit.Emit("snapshot.acquisition.started", "INFO", "STARTED", correlationId, true,
                new JsonObject { ["snapshotId"] = snapshotId, ["mode"] = mode });

            var kubernetes = await kubernetesSource.AcquireAsync(snapshotId, cancellationToken);
            var sql = await sqlSource.AcquireAsync(cancellationToken);
            var probes = await probeSource.AcquireAsync(cancellationToken);

            var sourceSuccesses = new List<string>();
            if (kubernetes.CoreSuccessful) sourceSuccesses.Add("kubernetes");
            if (sql.Successful) sourceSuccesses.Add("sql");
            var acquisitionStatus = sourceSuccesses.Count == 2 ? "COMPLETE" : sourceSuccesses.Count == 1 ? "DEGRADED" : "FAILED";

            var payload = new JsonObject
            {
                ["schema"] = "korenet.umbrella.snapshot/v1",
                ["snapshotId"] = snapshotId,
                ["correlationId"] = correlationId,
                ["capturedAtUtc"] = DateTimeOffset.UtcNow.ToString("O"),
                ["producer"] = new JsonObject
                {
                    ["service"] = "umbrella-snapshotter",
                    ["version"] = ConfigurationHelper.FirstNonEmpty(configuration, "APP_VERSION") ?? "7.7.7-repair-20261218",
                    ["mode"] = mode,
                    ["environment"] = ConfigurationHelper.FirstNonEmpty(configuration, "UMBRELLA_ENVIRONMENT", "DOTNET_ENVIRONMENT", "ASPNETCORE_ENVIRONMENT") ?? "UNKNOWN",
                    ["executionMode"] = ConfigurationHelper.FirstNonEmpty(configuration, "UMBRELLA_EXECUTION_MODE") ?? "UNKNOWN",
                    ["nodeName"] = Environment.GetEnvironmentVariable("NODE_NAME"),
                    ["podName"] = Environment.GetEnvironmentVariable("POD_NAME") ?? Environment.MachineName
                },
                ["configuration"] = ReadApprovedConfiguration(),
                ["fleet"] = new JsonObject
                {
                    ["kubernetes"] = kubernetes.Payload,
                    ["sql"] = sql.Payload,
                    ["operationalProbes"] = probes
                },
                ["acquisition"] = new JsonObject
                {
                    ["status"] = acquisitionStatus,
                    ["successfulSources"] = new JsonArray(sourceSuccesses.Select(source => (JsonNode)source).ToArray()),
                    ["requiredSources"] = new JsonArray("kubernetes", "sql"),
                    ["degradedSourcesRecordedTruthfully"] = true
                }
            };

            StructuredAudit.Emit("snapshot.acquisition.completed", acquisitionStatus == "FAILED" ? "HIGH" : "INFO", acquisitionStatus,
                correlationId, true,
                new JsonObject
                {
                    ["snapshotId"] = snapshotId,
                    ["kubernetesStatus"] = kubernetes.Payload["status"]?.GetValue<string>(),
                    ["sqlStatus"] = sql.Payload["status"]?.GetValue<string>(),
                    ["sqlErrorType"] = sql.Payload["errorType"]?.GetValue<string>(),
                    ["sqlError"] = sql.Payload["error"]?.GetValue<string>(),
                    ["successfulSources"] = new JsonArray(sourceSuccesses.Select(source => (JsonNode)source).ToArray())
                },
                acquisitionStatus == "FAILED" ? "No authoritative fleet state source could be acquired" : null);

            if (acquisitionStatus == "FAILED")
                throw new InvalidOperationException("Snapshot acquisition failed: neither Kubernetes nor SQL authoritative state could be read");

            var canonicalPayload = CanonicalJson.Canonicalize(payload);
            var payloadSha256 = CanonicalJson.Sha256Hex(canonicalPayload);
            var signingRequired = ConfigurationHelper.BooleanValue(configuration, "UMBRELLA_SIGNING_REQUIRED", true);
            if (!signingRequired) throw new InvalidOperationException("UMBRELLA_SIGNING_REQUIRED=false is not permitted for production umbrella snapshots");

            var signature = await signer.SignAsync(canonicalPayload, payloadSha256, cancellationToken);
            StructuredAudit.Emit("snapshot.signing.completed", "INFO", "SIGNED", correlationId, true,
                new JsonObject
                {
                    ["snapshotId"] = snapshotId,
                    ["payloadSha256"] = payloadSha256,
                    ["algorithm"] = signature["algorithm"]?.GetValue<string>(),
                    ["keyId"] = signature["keyId"]?.GetValue<string>(),
                    ["verification"] = signature["verification"]?.GetValue<string>(),
                    ["signed"] = true
                });

            var persistence = await persister.PersistAsync(snapshotId, correlationId, canonicalPayload, payloadSha256, signature, acquisitionStatus, cancellationToken);
            if (!persistence.Successful)
            {
                StructuredAudit.Emit("snapshot.persistence.failed", "HIGH", "FAILED", correlationId, true,
                    new JsonObject
                    {
                        ["snapshotId"] = snapshotId,
                        ["payloadSha256"] = payloadSha256,
                        ["persistence"] = persistence.Payload.DeepClone()
                    }, "Snapshot persistence did not complete across the configured authoritative stores");
                throw new InvalidOperationException("Snapshot persistence failed");
            }

            StructuredAudit.Emit("snapshot.persistence.completed", "INFO", "PERSISTED", correlationId, true,
                new JsonObject
                {
                    ["snapshotId"] = snapshotId,
                    ["payloadSha256"] = payloadSha256,
                    ["persistence"] = persistence.Payload.DeepClone()
                });

            var envelope = new JsonObject
            {
                ["schema"] = "korenet.umbrella.snapshot-envelope/v1",
                ["snapshotId"] = snapshotId,
                ["correlationId"] = correlationId,
                ["payload"] = payload,
                ["canonicalPayloadSha256"] = payloadSha256,
                ["signature"] = signature,
                ["persistence"] = persistence.Payload,
                ["completedAtUtc"] = DateTimeOffset.UtcNow.ToString("O")
            };

            var finalAudit = new JsonObject
            {
                ["snapshotId"] = snapshotId,
                ["payloadSha256"] = payloadSha256,
                ["signed"] = true,
                ["acquisitionStatus"] = acquisitionStatus,
                ["persistenceStatus"] = persistence.Payload["status"]?.GetValue<string>(),
                ["executionPerformed"] = true
            };
            var auditDelivery = await auditPublisher.PublishAsync("snapshot.cycle.completed", correlationId, finalAudit, cancellationToken);
            finalAudit["auditDelivery"] = auditDelivery;
            StructuredAudit.Emit("snapshot.cycle.completed", "INFO", "COMPLETED", correlationId, true, finalAudit);

            runtimeState.RecordSuccess(envelope);
            return new SnapshotCycleResult(true, envelope, null);
        }
        catch (Exception error) when (error is not OperationCanceledException || !cancellationToken.IsCancellationRequested)
        {
            var safeError = error.GetType().Name + ": " + error.Message;
            StructuredAudit.Emit("snapshot.cycle.failed", "HIGH", "FAILED", correlationId, true,
                new JsonObject
                {
                    ["snapshotId"] = snapshotId,
                    ["signed"] = false,
                    ["auditDelivery"] = "LOCAL_STDERR_ONLY"
                }, safeError);
            runtimeState.RecordFailure(safeError);
            return new SnapshotCycleResult(false, null, safeError);
        }
        finally
        {
            _cycleGate.Release();
        }
    }

    private static JsonObject ReadApprovedConfiguration()
    {
        string? Env(string key) => Environment.GetEnvironmentVariable(key);
        JsonObject Flags(params string[] keys)
        {
            var obj = new JsonObject();
            foreach (var key in keys)
            {
                var raw = Env(key);
                obj[key] = new JsonObject
                {
                    ["configured"] = raw is not null,
                    ["value"] = raw,
                    ["enabled"] = string.Equals(raw, "true", StringComparison.OrdinalIgnoreCase) || string.Equals(raw, "ENABLED", StringComparison.OrdinalIgnoreCase)
                };
            }
            return obj;
        }

        var scalarKeys = new[]
        {
            "UMBRELLA_ENVIRONMENT", "UMBRELLA_EXECUTION_MODE", "UMBRELLA_SIMULATION", "UMBRELLA_DRY_RUN", "UMBRELLA_ROLLBACK",
            "UMBRELLA_EXTERNAL_DISPATCH_MODE", "UMBRELLA_BANKS", "UMBRELLA_BLOCKER_CLASSES",
            "UMBRELLA_DASHBOARD_SNAPSHOT_INTERVAL_SECONDS", "UMBRELLA_STATE_STALL_THRESHOLD_SECONDS", "UMBRELLA_SLA_BREACH_LOOKBACK_HOURS",
            "UMBRELLA_SIGNING_PROVIDER", "UMBRELLA_SIGNING_REQUIRED", "SLA_DEFAULT_MINUTES", "SLA_URGENT_MINUTES",
            "SLA_HIGH_VALUE_MINUTES", "SLA_CROSS_BORDER_MINUTES", "LEDGER_EVENT_STREAM_URL", "AUDIT_STORE_URL"
        };
        var scalars = new JsonObject();
        var missing = new JsonArray();
        foreach (var key in scalarKeys)
        {
            var value = Env(key);
            scalars[key] = value;
            if (value is null) missing.Add(key);
        }

        return new JsonObject
        {
            ["scalars"] = scalars,
            ["missingKeys"] = missing,
            ["rails"] = Flags("RAIL_SWIFT_ENABLED", "RAIL_RTGS_ENABLED", "RAIL_EFT_ENABLED", "RAIL_ACH_ENABLED", "RAIL_SEPA_ENABLED",
                "RAIL_FEDWIRE_ENABLED", "RAIL_TARGET2_ENABLED", "RAIL_CHAPS_ENABLED", "RAIL_FPS_ENABLED", "RAIL_BLOCKCHAIN_ENABLED"),
            ["corridors"] = Flags("DOMESTIC_CORRIDORS_ENABLED", "CROSS_BORDER_CORRIDORS_ENABLED", "INTERNATIONAL_CORRIDORS_ENABLED",
                "TOPOLOGY_HYDRATION_ENABLED", "UETR_SYNC_ENABLED", "IUV_SYNC_ENABLED"),
            ["mesh"] = Flags("ACCOUNTS_ALIGNED", "VAULTS_ALIGNED", "INFINITY_MESH_ALIGNED", "GLOBAL_MESH_ALIGNED", "KORE_MESH_ALIGNED",
                "SATELLITE_NETWORK_ALIGNED", "ATOMIC_SETTLEMENT_REQUIRED", "TWO_PHASE_COMMIT_REQUIRED", "FINALITY_PROOF_REQUIRED",
                "PAYMENT_CLEARING_ALIGNED", "CLEARING_SETTLEMENT_ALIGNED")
        };
    }
}

public sealed record SnapshotCycleResult(bool Successful, JsonObject? Envelope, string? Error);
