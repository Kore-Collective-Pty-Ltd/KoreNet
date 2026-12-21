using System.Net;
using System.Net.Security;
using System.Security.Cryptography.X509Certificates;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace UmbrellaSnapshotter;

public sealed class KubernetesSnapshotSource(IConfiguration configuration)
{
    private const string ServiceAccountDirectory = "/var/run/secrets/kubernetes.io/serviceaccount";

    public async Task<KubernetesAcquisitionResult> AcquireAsync(string snapshotId, CancellationToken cancellationToken)
    {
        var result = new JsonObject
        {
            ["scope"] = "namespace",
            ["namespace"] = ConfigurationHelper.FirstNonEmpty(configuration, "POD_NAMESPACE", "SNAPSHOT_NAMESPACE") ?? "default"
        };
        var sources = new JsonObject();
        result["sources"] = sources;

        var host = Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_HOST");
        var port = Environment.GetEnvironmentVariable("KUBERNETES_SERVICE_PORT") ?? "443";
        var tokenPath = Path.Combine(ServiceAccountDirectory, "token");
        var caPath = Path.Combine(ServiceAccountDirectory, "ca.crt");
        if (string.IsNullOrWhiteSpace(host) || !File.Exists(tokenPath) || !File.Exists(caPath))
        {
            result["status"] = "UNAVAILABLE";
            result["error"] = "Kubernetes in-cluster service-account credentials are not mounted";
            return new KubernetesAcquisitionResult(result, false);
        }

        try
        {
            var token = (await File.ReadAllTextAsync(tokenPath, cancellationToken)).Trim();
            var caCertificate = X509CertificateLoader.LoadCertificate(await File.ReadAllBytesAsync(caPath, cancellationToken));
            using var handler = new HttpClientHandler
            {
                AllowAutoRedirect = false,
                UseProxy = false
            };
            handler.ServerCertificateCustomValidationCallback = (_, certificate, _, errors) =>
                ValidateKubernetesCertificate(certificate, caCertificate, errors);
            using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(12) };
            client.BaseAddress = new Uri($"https://{host}:{port}");
            client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            client.DefaultRequestHeaders.Accept.ParseAdd("application/json");

            var namespaceName = result["namespace"]!.GetValue<string>();
            var escapedNamespace = Uri.EscapeDataString(namespaceName);
            var pods = await GetCollectionAsync(client, $"/api/v1/namespaces/{escapedNamespace}/pods", 500, cancellationToken);
            var services = await GetCollectionAsync(client, $"/api/v1/namespaces/{escapedNamespace}/services", 500, cancellationToken);
            var configMaps = await GetCollectionAsync(client, $"/api/v1/namespaces/{escapedNamespace}/configmaps", 500, cancellationToken);
            var deployments = await GetCollectionAsync(client, $"/apis/apps/v1/namespaces/{escapedNamespace}/deployments", 500, cancellationToken);
            var cronJobs = await GetCollectionAsync(client, $"/apis/batch/v1/namespaces/{escapedNamespace}/cronjobs", 200, cancellationToken);

            sources["pods"] = pods.SourceStatus;
            sources["services"] = services.SourceStatus;
            sources["configMaps"] = configMaps.SourceStatus;
            sources["deployments"] = deployments.SourceStatus;
            sources["cronJobs"] = cronJobs.SourceStatus;

            var coreSuccessful = pods.Success && services.Success;
            result["status"] = coreSuccessful ? (pods.Success && services.Success && configMaps.Success ? "OK" : "PARTIAL") : "FAILED";
            result["capturedAtUtc"] = DateTimeOffset.UtcNow.ToString("O");
            result["pods"] = BuildPodSnapshot(pods.Items);
            result["services"] = BuildServiceSnapshot(services.Items);
            result["configMaps"] = BuildConfigMapSnapshot(configMaps.Items);
            result["deployments"] = BuildWorkloadControllerSnapshot(deployments.Items, deployments.Success, deployments.Error);
            result["cronJobs"] = BuildWorkloadControllerSnapshot(cronJobs.Items, cronJobs.Success, cronJobs.Error);
            return new KubernetesAcquisitionResult(result, coreSuccessful);
        }
        catch (Exception error) when (error is HttpRequestException or TaskCanceledException or JsonException or InvalidDataException or IOException or UnauthorizedAccessException)
        {
            result["status"] = "FAILED";
            result["error"] = error.GetType().Name;
            return new KubernetesAcquisitionResult(result, false);
        }
    }

    private static bool ValidateKubernetesCertificate(X509Certificate2? certificate, X509Certificate2 caCertificate, SslPolicyErrors errors)
    {
        if (certificate is null) return false;
        if (errors == SslPolicyErrors.None) return true;
        if ((errors & SslPolicyErrors.RemoteCertificateNameMismatch) != 0) return false;
        using var chain = new X509Chain();
        chain.ChainPolicy.RevocationMode = X509RevocationMode.NoCheck;
        chain.ChainPolicy.TrustMode = X509ChainTrustMode.CustomRootTrust;
        chain.ChainPolicy.CustomTrustStore.Add(caCertificate);
        return chain.Build(certificate);
    }

    private static async Task<KubernetesCollectionResult> GetCollectionAsync(HttpClient client, string path, int pageSize, CancellationToken cancellationToken)
    {
        var items = new JsonArray();
        string? continuation = null;
        var pages = 0;
        try
        {
            do
            {
                var separator = path.Contains('?') ? "&" : "?";
                var continuePart = continuation is null ? string.Empty : "&continue=" + Uri.EscapeDataString(continuation);
                using var response = await client.GetAsync($"{path}{separator}limit={pageSize}{continuePart}", cancellationToken);
                if (!response.IsSuccessStatusCode)
                {
                    return new KubernetesCollectionResult(items, false,
                        SourceStatus(response.StatusCode, response.StatusCode == HttpStatusCode.Forbidden ? "RBAC_FORBIDDEN" : "HTTP_ERROR"),
                        ((int)response.StatusCode).ToString());
                }

                await using var stream = await response.Content.ReadAsStreamAsync(cancellationToken);
                var document = await JsonNode.ParseAsync(stream, cancellationToken: cancellationToken);
                if (document?["items"] is JsonArray pageItems)
                {
                    foreach (var item in pageItems)
                    {
                        if (item is not null) items.Add(item.DeepClone());
                    }
                }
                continuation = document?["metadata"]?["continue"]?.GetValue<string>();
                pages++;
            } while (!string.IsNullOrWhiteSpace(continuation) && pages < 8);

            return new KubernetesCollectionResult(items, true, SourceStatus(HttpStatusCode.OK, "OK", pages), null);
        }
        catch (Exception error) when (error is HttpRequestException or TaskCanceledException or JsonException)
        {
            return new KubernetesCollectionResult(items, false,
                new JsonObject { ["status"] = "REQUEST_FAILED", ["errorType"] = error.GetType().Name },
                error.GetType().Name);
        }
    }

    private static JsonObject SourceStatus(HttpStatusCode statusCode, string status, int pages = 0) => new()
    {
        ["status"] = status,
        ["httpStatus"] = (int)statusCode,
        ["pagesRead"] = pages
    };

    private static JsonObject BuildPodSnapshot(JsonArray pods)
    {
        var phaseCounts = new JsonObject();
        var namespaceCounts = new JsonObject();
        var umbrellaPods = new JsonArray();
        var unhealthyPods = new JsonArray();
        var totalRestarts = 0;
        var readyCount = 0;
        var succeededCount = 0;
        var unhealthyTotal = 0;

        foreach (var podNode in pods.OfType<JsonObject>())
        {
            var metadata = podNode["metadata"] as JsonObject;
            var status = podNode["status"] as JsonObject;
            var spec = podNode["spec"] as JsonObject;
            var name = metadata?["name"]?.GetValue<string>() ?? "unknown";
            var namespaceName = metadata?["namespace"]?.GetValue<string>() ?? "unknown";
            var phase = status?["phase"]?.GetValue<string>() ?? "Unknown";
            Increment(phaseCounts, phase);
            Increment(namespaceCounts, namespaceName);

            var containerStatuses = status?["containerStatuses"] as JsonArray ?? new JsonArray();
            var readyContainers = containerStatuses.OfType<JsonObject>().Count(c => c["ready"]?.GetValue<bool>() == true);
            var totalContainers = Math.Max(containerStatuses.Count, (spec?["containers"] as JsonArray)?.Count ?? 0);
            var restarts = containerStatuses.OfType<JsonObject>().Sum(c => c["restartCount"]?.GetValue<int>() ?? 0);
            totalRestarts += restarts;
            var phaseHealthy = phase == "Succeeded" || (phase == "Running" && totalContainers > 0 && readyContainers == totalContainers);
            if (phaseHealthy && phase == "Running") readyCount++;
            if (phase == "Succeeded") succeededCount++;

            var labels = metadata?["labels"] as JsonObject;
            var app = labels?["app"]?.GetValue<string>() ?? labels?["app.kubernetes.io/name"]?.GetValue<string>() ?? string.Empty;
            var isUmbrella = name.StartsWith("umbrella-", StringComparison.OrdinalIgnoreCase) ||
                             app.StartsWith("umbrella-", StringComparison.OrdinalIgnoreCase);
            var images = new JsonArray();
            foreach (var container in (spec?["containers"] as JsonArray ?? new JsonArray()).OfType<JsonObject>())
            {
                if (container["image"]?.GetValue<string>() is { } image) images.Add(image);
            }

            var record = new JsonObject
            {
                ["name"] = name,
                ["namespace"] = namespaceName,
                ["app"] = app,
                ["phase"] = phase,
                ["readyContainers"] = readyContainers,
                ["totalContainers"] = totalContainers,
                ["restartCount"] = restarts,
                ["nodeName"] = spec?["nodeName"]?.GetValue<string>(),
                ["serviceAccountName"] = spec?["serviceAccountName"]?.GetValue<string>(),
                ["createdAtUtc"] = metadata?["creationTimestamp"]?.GetValue<string>(),
                ["images"] = images
            };
            if (isUmbrella) umbrellaPods.Add(record.DeepClone());
            if (!phaseHealthy && phase != "Succeeded")
            {
                unhealthyTotal++;
                unhealthyPods.Add(record.DeepClone());
            }
        }

        unhealthyPods = new JsonArray(unhealthyPods.OfType<JsonObject>()
            .OrderByDescending(p => p["restartCount"]?.GetValue<int>() ?? 0)
            .ThenBy(p => p["name"]?.GetValue<string>(), StringComparer.Ordinal)
            .Take(100)
            .Select(p => (JsonNode)p.DeepClone()).ToArray());

        return new JsonObject
        {
            ["total"] = pods.Count,
            ["readyRunning"] = readyCount,
            ["succeeded"] = succeededCount,
            ["unhealthy"] = unhealthyTotal,
            ["unhealthySampleCount"] = unhealthyPods.Count,
            ["totalContainerRestarts"] = totalRestarts,
            ["phaseCounts"] = phaseCounts,
            ["namespaceCounts"] = namespaceCounts,
            ["umbrellaComponents"] = umbrellaPods,
            ["unhealthySample"] = unhealthyPods
        };
    }

    private static JsonObject BuildServiceSnapshot(JsonArray services)
    {
        var umbrellaServices = new JsonArray();
        foreach (var serviceNode in services.OfType<JsonObject>())
        {
            var metadata = serviceNode["metadata"] as JsonObject;
            var spec = serviceNode["spec"] as JsonObject;
            var name = metadata?["name"]?.GetValue<string>() ?? "unknown";
            if (!name.StartsWith("umbrella-", StringComparison.OrdinalIgnoreCase)) continue;
            var ports = new JsonArray();
            foreach (var port in (spec?["ports"] as JsonArray ?? new JsonArray()).OfType<JsonObject>())
            {
                ports.Add(new JsonObject
                {
                    ["name"] = port["name"]?.GetValue<string>(),
                    ["port"] = port["port"]?.GetValue<int>(),
                    ["targetPort"] = port["targetPort"]?.ToJsonString()
                });
            }
            umbrellaServices.Add(new JsonObject
            {
                ["name"] = name,
                ["type"] = spec?["type"]?.GetValue<string>(),
                ["clusterIP"] = spec?["clusterIP"]?.GetValue<string>(),
                ["ports"] = ports
            });
        }
        return new JsonObject
        {
            ["total"] = services.Count,
            ["umbrellaServices"] = umbrellaServices
        };
    }

    private static JsonObject BuildConfigMapSnapshot(JsonArray configMaps)
    {
        var umbrellaConfigMaps = new JsonArray();
        foreach (var configMapNode in configMaps.OfType<JsonObject>())
        {
            var metadata = configMapNode["metadata"] as JsonObject;
            var name = metadata?["name"]?.GetValue<string>() ?? "unknown";
            if (!name.StartsWith("umbrella", StringComparison.OrdinalIgnoreCase)) continue;
            var data = configMapNode["data"] as JsonObject ?? new JsonObject();
            var canonical = CanonicalJson.Canonicalize(data);
            umbrellaConfigMaps.Add(new JsonObject
            {
                ["name"] = name,
                ["keyCount"] = data.Count,
                ["keys"] = new JsonArray(data.Select(pair => (JsonNode)pair.Key).ToArray()),
                ["dataSha256"] = CanonicalJson.Sha256Hex(canonical)
            });
        }
        return new JsonObject
        {
            ["total"] = configMaps.Count,
            ["umbrellaConfigMaps"] = umbrellaConfigMaps
        };
    }

    private static JsonObject BuildWorkloadControllerSnapshot(JsonArray controllers, bool success, string? error)
    {
        var entries = new JsonArray();
        foreach (var controllerNode in controllers.OfType<JsonObject>().Take(150))
        {
            var metadata = controllerNode["metadata"] as JsonObject;
            var spec = controllerNode["spec"] as JsonObject;
            var status = controllerNode["status"] as JsonObject;
            entries.Add(new JsonObject
            {
                ["name"] = metadata?["name"]?.GetValue<string>(),
                ["replicas"] = spec?["replicas"]?.GetValue<int>(),
                ["readyReplicas"] = status?["readyReplicas"]?.GetValue<int>(),
                ["availableReplicas"] = status?["availableReplicas"]?.GetValue<int>(),
                ["schedule"] = spec?["schedule"]?.GetValue<string>(),
                ["suspend"] = spec?["suspend"]?.GetValue<bool?>(),
                ["lastScheduleTime"] = status?["lastScheduleTime"]?.GetValue<string>()
            });
        }
        return new JsonObject
        {
            ["captureStatus"] = success ? "OK" : "UNAVAILABLE",
            ["captureError"] = error,
            ["total"] = controllers.Count,
            ["items"] = entries
        };
    }

    private static void Increment(JsonObject counts, string key)
    {
        counts[key] = (counts[key]?.GetValue<int>() ?? 0) + 1;
    }
}

public sealed record KubernetesAcquisitionResult(JsonObject Payload, bool CoreSuccessful);
internal sealed record KubernetesCollectionResult(JsonArray Items, bool Success, JsonObject SourceStatus, string? Error);
