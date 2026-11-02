using System.Collections.Concurrent;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Fabric.Data.Entities;
using Fabric.Data.Services;
using KoreNet.Common.Security;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Routing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Fabric.Data.Endpoints;

public static class FabricCryptoRelayEndpoints
{
    /// <summary>Authorization policy guarding the value-moving relay routes.</summary>
    public const string SendPolicy = "FabricCryptoRelaySend";

    public static IServiceCollection AddFabricCryptoRelay(this IServiceCollection services)
    {
        services.AddHttpClient("FabricCryptoRelay", client =>
        {
            client.Timeout = TimeSpan.FromMinutes(2);
        });
        services.AddScoped<IFabricCryptoRelayWithdrawalStore, EfFabricCryptoRelayWithdrawalStore>();
        // Only service tokens minted for the relay may broadcast; an ordinary user token
        // that satisfies the host's authenticated-user fallback policy is refused (403).
        services.AddAuthorization(options => options.AddPolicy(SendPolicy, policy => policy
            .RequireAuthenticatedUser()
            .RequireRole(FabricServiceRoles.CryptoRelaySender)));
        return services;
    }

    public static IEndpointRouteBuilder MapFabricCryptoRelayEndpoints(this IEndpointRouteBuilder app)
    {
        // Cast to Delegate so the returned IResult is written to the response; the RequestDelegate
        // overload discards it and every call would return an empty 200.
        app.MapPost("/api/bitcoin/send", (Delegate)SendBitcoinAsync).RequireAuthorization(SendPolicy);
        app.MapPost("/api/ethereum/send", (Delegate)SendEthereumAsync).RequireAuthorization(SendPolicy);
        app.MapPost("/api/stablecoin/usdt/send", (Delegate)((HttpContext ctx) => SendStablecoinAsync(ctx, "USDT"))).RequireAuthorization(SendPolicy);
        app.MapPost("/api/stablecoin/usdc/send", (Delegate)((HttpContext ctx) => SendStablecoinAsync(ctx, "USDC"))).RequireAuthorization(SendPolicy);
        app.MapGet("/api/blockchain/withdrawal-status/{txId}", GetWithdrawalStatusAsync);
        app.MapGet("/api/blockchain/readiness", (Delegate)GetRelayReadinessAsync);
        return app;
    }

    private static async Task<IResult> SendBitcoinAsync(HttpContext context)
    {
        var logger = context.RequestServices.GetRequiredService<ILoggerFactory>().CreateLogger("FabricCryptoRelay");
        var store = context.RequestServices.GetRequiredService<IFabricCryptoRelayWithdrawalStore>();
        var request = await context.Request.ReadFromJsonAsync<FabricCryptoSendRequest>();
        if (request == null || string.IsNullOrWhiteSpace(request.DestinationAddress) || request.Amount <= 0)
        {
            return Results.BadRequest(new { error = "destinationAddress and amount are required" });
        }

        var idempotencyKey = string.IsNullOrWhiteSpace(request.IdempotencyKey)
            ? Guid.NewGuid().ToString("N")
            : request.IdempotencyKey;

        var existing = await store.FindByIdempotencyKeyAsync(idempotencyKey, context.RequestAborted);
        if (existing != null)
        {
            return Results.Ok(ToSendResponse(existing, idempotencyKey));
        }

        try
        {
            var txHash = await BroadcastBitcoinAsync(context, request, logger);
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return Results.Json(new { error = "Bitcoin broadcast failed", status = "failed" }, statusCode: 502);
            }

            var record = await store.SaveAsync(new FabricCryptoRelayWithdrawalEntity
            {
                IdempotencyKey = idempotencyKey,
                TxHash = txHash,
                Symbol = "BTC",
                Amount = request.Amount,
                DestinationAddress = request.DestinationAddress,
                VaultId = request.VaultId,
                Network = request.Network ?? "mainnet",
                Status = "broadcast",
                Confirmations = 0,
                CreatedAt = DateTime.UtcNow
            }, context.RequestAborted);

            return Results.Ok(ToSendResponse(record, idempotencyKey));
        }
        catch (DbUpdateException ex) when (IsUniqueViolation(ex))
        {
            var replay = await store.FindByIdempotencyKeyAsync(idempotencyKey, context.RequestAborted);
            if (replay != null)
            {
                return Results.Ok(ToSendResponse(replay, idempotencyKey));
            }

            throw;
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Fabric bitcoin send failed for {IdempotencyKey}", idempotencyKey);
            return Results.Json(new { error = ex.Message, status = "failed" }, statusCode: 502);
        }
    }

    private static async Task<string?> BroadcastBitcoinAsync(HttpContext context, FabricCryptoSendRequest request, ILogger logger)
    {
        var rpcUrl = Environment.GetEnvironmentVariable("BITCOIN_RPC_URL")
            ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_ENDPOINT");
        var rpcUser = Environment.GetEnvironmentVariable("BITCOIN_RPC_USERNAME")
            ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_USER");
        var rpcPassword = Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD");

        if (!string.IsNullOrWhiteSpace(rpcUrl) && !string.IsNullOrWhiteSpace(rpcUser) && !string.IsNullOrWhiteSpace(rpcPassword))
        {
            var wallet = Environment.GetEnvironmentVariable("BITCOIN_WALLET_NAME") ?? "standard-bank-infinity";
            var rpcEndpoint = rpcUrl.TrimEnd('/') + $"/wallet/{Uri.EscapeDataString(wallet)}";
            return await CallBitcoinRpcSendToAddressAsync(context, rpcEndpoint, rpcUser, rpcPassword, request, logger);
        }

        var bitcoinServiceUrl = Environment.GetEnvironmentVariable("BITCOIN_SERVICE_URL")
            ?? "http://bitcoin-service.korenet.svc:80";
        var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
        var client = clientFactory.CreateClient("FabricCryptoRelay");
        var payload = new
        {
            fromAccount = request.VaultId ?? "fabric-relay",
            toAddress = request.DestinationAddress,
            amountBTC = (double)request.Amount,
            priority = MapPriority(request.Priority),
            skipCompliance = false
        };
        var response = await client.PostAsJsonAsync($"{bitcoinServiceUrl.TrimEnd('/')}/btc/send", payload);
        var body = await response.Content.ReadAsStringAsync();
        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException($"bitcoin-service returned {(int)response.StatusCode}: {body}");
        }

        using var doc = JsonDocument.Parse(body);
        if (doc.RootElement.TryGetProperty("txid", out var txidProp))
        {
            return txidProp.GetString();
        }
        if (doc.RootElement.TryGetProperty("txHash", out var txHashProp))
        {
            return txHashProp.GetString();
        }

        return null;
    }

    private static async Task<string?> CallBitcoinRpcSendToAddressAsync(
        HttpContext context,
        string rpcEndpoint,
        string rpcUser,
        string rpcPassword,
        FabricCryptoSendRequest request,
        ILogger logger)
    {
        var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
        var client = clientFactory.CreateClient("FabricCryptoRelay");
        var authBytes = Convert.ToBase64String(Encoding.ASCII.GetBytes($"{rpcUser}:{rpcPassword}"));
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", authBytes);

        var rpcPayload = new
        {
            jsonrpc = "1.0",
            id = request.IdempotencyKey ?? Guid.NewGuid().ToString("N"),
            method = "sendtoaddress",
            @params = new object[]
            {
                request.DestinationAddress,
                (double)request.Amount,
                request.Memo ?? "Fabric.Data withdrawal",
                "KoreNet fabric relay"
            }
        };

        var response = await client.PostAsJsonAsync(rpcEndpoint, rpcPayload);
        var body = await response.Content.ReadAsStringAsync();
        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException($"Bitcoin RPC failed: {(int)response.StatusCode} {body}");
        }

        using var doc = JsonDocument.Parse(body);
        if (doc.RootElement.TryGetProperty("result", out var result) && result.ValueKind == JsonValueKind.String)
        {
            return result.GetString();
        }

        if (doc.RootElement.TryGetProperty("error", out var error) && error.ValueKind != JsonValueKind.Null)
        {
            var message = error.TryGetProperty("message", out var msg) ? msg.GetString() : body;
            throw new InvalidOperationException($"Bitcoin RPC error: {message}");
        }

        logger.LogWarning("Unexpected Bitcoin RPC response: {Body}", body);
        return null;
    }

    private static async Task<IResult> SendEthereumAsync(HttpContext context)
    {
        return await RelayToEthereumNodeAsync(context, "ETH");
    }

    private static async Task<IResult> SendStablecoinAsync(HttpContext context, string symbol = "USDT")
    {
        return await RelayToEthereumNodeAsync(context, symbol);
    }

    private static async Task<IResult> RelayToEthereumNodeAsync(HttpContext context, string symbol)
    {
        var logger = context.RequestServices.GetRequiredService<ILoggerFactory>().CreateLogger("FabricCryptoRelay");
        var store = context.RequestServices.GetRequiredService<IFabricCryptoRelayWithdrawalStore>();
        var request = await context.Request.ReadFromJsonAsync<FabricCryptoSendRequest>();
        if (request == null || string.IsNullOrWhiteSpace(request.DestinationAddress) || request.Amount <= 0)
        {
            return Results.BadRequest(new { error = "destinationAddress and amount are required" });
        }

        var idempotencyKey = string.IsNullOrWhiteSpace(request.IdempotencyKey)
            ? Guid.NewGuid().ToString("N")
            : request.IdempotencyKey;

        var existing = await store.FindByIdempotencyKeyAsync(idempotencyKey, context.RequestAborted);
        if (existing != null)
        {
            return Results.Ok(ToSendResponse(existing, idempotencyKey));
        }

        var ethereumNodeUrl = Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
            ?? "http://ethereum-node.korenet.svc:80";
        var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
        var client = clientFactory.CreateClient("FabricCryptoRelay");

        var payload = new
        {
            vaultId = request.VaultId,
            cryptocurrency = symbol,
            amount = request.Amount,
            destinationAddress = request.DestinationAddress,
            network = request.Network ?? "mainnet",
            priority = request.Priority ?? "HIGH",
            idempotencyKey,
            useProductionMode = true
        };

        try
        {
            var response = await client.PostAsJsonAsync($"{ethereumNodeUrl.TrimEnd('/')}/api/v1/transfer", payload);
            var body = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                return Results.Json(new { error = body, status = "failed" }, statusCode: (int)response.StatusCode);
            }

            using var doc = JsonDocument.Parse(body);
            var txHash = doc.RootElement.TryGetProperty("txHash", out var txProp) ? txProp.GetString()
                : doc.RootElement.TryGetProperty("transactionId", out var tidProp) ? tidProp.GetString()
                : idempotencyKey;

            var record = await store.SaveAsync(new FabricCryptoRelayWithdrawalEntity
            {
                IdempotencyKey = idempotencyKey,
                TxHash = txHash,
                Symbol = symbol,
                Amount = request.Amount,
                DestinationAddress = request.DestinationAddress,
                VaultId = request.VaultId,
                Network = request.Network ?? "mainnet",
                Status = "broadcast",
                Confirmations = 0,
                CreatedAt = DateTime.UtcNow
            }, context.RequestAborted);

            return Results.Ok(ToSendResponse(record, idempotencyKey));
        }
        catch (DbUpdateException ex) when (IsUniqueViolation(ex))
        {
            var replay = await store.FindByIdempotencyKeyAsync(idempotencyKey, context.RequestAborted);
            if (replay != null)
            {
                return Results.Ok(ToSendResponse(replay, idempotencyKey));
            }

            throw;
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Fabric {Symbol} send failed for {IdempotencyKey}", symbol, idempotencyKey);
            return Results.Json(new { error = ex.Message, status = "failed" }, statusCode: 502);
        }
    }

    private static async Task<IResult> GetWithdrawalStatusAsync(HttpContext context, string txId)
    {
        var store = context.RequestServices.GetRequiredService<IFabricCryptoRelayWithdrawalStore>();
        var record = await store.FindByKeyAsync(txId, context.RequestAborted);
        if (record == null)
        {
            return Results.Json(new
            {
                status = "unknown",
                confirmations = 0,
                timestamp = DateTime.UtcNow.ToString("O"),
                error = "Withdrawal record not found; verify txId or idempotencyKey"
            }, statusCode: 404);
        }

        var refreshed = await RefreshConfirmationsAsync(context, record);
        if (refreshed.Confirmations != record.Confirmations || refreshed.Status != record.Status)
        {
            refreshed = await store.UpdateAsync(refreshed, context.RequestAborted);
        }

        return Results.Ok(new
        {
            status = refreshed.Status,
            confirmations = refreshed.Confirmations,
            txHash = refreshed.TxHash,
            idempotencyKey = refreshed.IdempotencyKey,
            timestamp = refreshed.UpdatedAt?.ToString("O") ?? refreshed.CreatedAt.ToString("O"),
            details = $"{refreshed.Symbol} withdrawal to {MaskAddress(refreshed.DestinationAddress)}"
        });
    }

    private static async Task<FabricCryptoRelayWithdrawalEntity> RefreshConfirmationsAsync(
        HttpContext context,
        FabricCryptoRelayWithdrawalEntity record)
    {
        if (string.IsNullOrWhiteSpace(record.TxHash))
        {
            return record;
        }

        try
        {
            if (string.Equals(record.Symbol, "BTC", StringComparison.OrdinalIgnoreCase))
            {
                var confirmations = await QueryBitcoinConfirmationsAsync(context, record.TxHash);
                if (confirmations >= 0)
                {
                    record.Confirmations = confirmations;
                    record.Status = confirmations > 0 ? "confirmed" : record.Status;
                }
            }
            else
            {
                var confirmations = await QueryEthereumConfirmationsAsync(context, record.TxHash);
                if (confirmations >= 0)
                {
                    record.Confirmations = confirmations;
                    record.Status = confirmations > 0 ? "confirmed" : record.Status;
                }
            }
        }
        catch
        {
            // Keep persisted status when chain probe fails.
        }

        return record;
    }

    private static async Task<int> QueryBitcoinConfirmationsAsync(HttpContext context, string txHash)
    {
        var rpcUrl = Environment.GetEnvironmentVariable("BITCOIN_RPC_URL")
            ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_ENDPOINT");
        var rpcUser = Environment.GetEnvironmentVariable("BITCOIN_RPC_USERNAME")
            ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_USER");
        var rpcPassword = Environment.GetEnvironmentVariable("BITCOIN_RPC_PASSWORD");
        if (string.IsNullOrWhiteSpace(rpcUrl) || string.IsNullOrWhiteSpace(rpcUser) || string.IsNullOrWhiteSpace(rpcPassword))
        {
            return -1;
        }

        var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
        var client = clientFactory.CreateClient("FabricCryptoRelay");
        var authBytes = Convert.ToBase64String(Encoding.ASCII.GetBytes($"{rpcUser}:{rpcPassword}"));
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", authBytes);

        var payload = new
        {
            jsonrpc = "1.0",
            id = txHash,
            method = "gettransaction",
            @params = new object[] { txHash }
        };
        var response = await client.PostAsJsonAsync(rpcUrl.TrimEnd('/'), payload);
        if (!response.IsSuccessStatusCode)
        {
            return -1;
        }

        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        if (doc.RootElement.TryGetProperty("result", out var result)
            && result.TryGetProperty("confirmations", out var conf)
            && conf.TryGetInt32(out var count))
        {
            return count;
        }

        return -1;
    }

    private static async Task<int> QueryEthereumConfirmationsAsync(HttpContext context, string txHash)
    {
        var ethNode = Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
            ?? "http://ethereum-node.korenet.svc:80";
        var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
        var client = clientFactory.CreateClient("FabricCryptoRelay");

        var receiptPayload = new
        {
            jsonrpc = "2.0",
            id = 1,
            method = "eth_getTransactionReceipt",
            @params = new object[] { txHash.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? txHash : $"0x{txHash}" }
        };
        var receiptResponse = await client.PostAsJsonAsync($"{ethNode.TrimEnd('/')}/", receiptPayload);
        if (!receiptResponse.IsSuccessStatusCode)
        {
            return -1;
        }

        using var receiptDoc = JsonDocument.Parse(await receiptResponse.Content.ReadAsStringAsync());
        if (!receiptDoc.RootElement.TryGetProperty("result", out var result) || result.ValueKind == JsonValueKind.Null)
        {
            return 0;
        }

        if (!result.TryGetProperty("blockNumber", out var blockHex) || blockHex.ValueKind != JsonValueKind.String)
        {
            return 0;
        }

        var latestPayload = new { jsonrpc = "2.0", id = 2, method = "eth_blockNumber", @params = Array.Empty<object>() };
        var latestResponse = await client.PostAsJsonAsync($"{ethNode.TrimEnd('/')}/", latestPayload);
        if (!latestResponse.IsSuccessStatusCode)
        {
            return 1;
        }

        using var latestDoc = JsonDocument.Parse(await latestResponse.Content.ReadAsStringAsync());
        if (!latestDoc.RootElement.TryGetProperty("result", out var latestHex) || latestHex.ValueKind != JsonValueKind.String)
        {
            return 1;
        }

        var blockNumber = Convert.ToInt64(blockHex.GetString()!.Replace("0x", "", StringComparison.OrdinalIgnoreCase), 16);
        var latestBlock = Convert.ToInt64(latestHex.GetString()!.Replace("0x", "", StringComparison.OrdinalIgnoreCase), 16);
        return latestBlock >= blockNumber ? (int)(latestBlock - blockNumber + 1) : 0;
    }

    private static async Task<IResult> GetRelayReadinessAsync(HttpContext context)
    {
        var checks = new Dictionary<string, string>();
        var ready = true;

        var rpcUrl = Environment.GetEnvironmentVariable("BITCOIN_RPC_URL")
            ?? Environment.GetEnvironmentVariable("BITCOIN_RPC_ENDPOINT");
        var bitcoinServiceUrl = Environment.GetEnvironmentVariable("BITCOIN_SERVICE_URL")
            ?? "http://bitcoin-service.korenet.svc:80";
        checks["bitcoinRpcConfigured"] = string.IsNullOrWhiteSpace(rpcUrl) ? "not_configured" : "configured";
        checks["bitcoinServiceEndpoint"] = bitcoinServiceUrl;

        var ethNode = Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
            ?? "http://ethereum-node.korenet.svc:80";
        checks["ethereumNodeEndpoint"] = ethNode;

        var clientFactory = context.RequestServices.GetRequiredService<IHttpClientFactory>();
        var client = clientFactory.CreateClient("FabricCryptoRelay");
        client.Timeout = TimeSpan.FromSeconds(10);

        if (!string.IsNullOrWhiteSpace(rpcUrl))
        {
            checks["bitcoinPath"] = "rpc";
        }
        else
        {
            try
            {
                var bitcoinHealth = await client.GetAsync($"{bitcoinServiceUrl.TrimEnd('/')}/health");
                checks["bitcoinService"] = bitcoinHealth.IsSuccessStatusCode
                    ? "reachable"
                    : $"http_{(int)bitcoinHealth.StatusCode}";
                if (!bitcoinHealth.IsSuccessStatusCode)
                {
                    ready = false;
                }
            }
            catch (Exception ex)
            {
                checks["bitcoinService"] = $"unreachable:{ex.Message}";
                ready = false;
            }
        }

        try
        {
            var health = await client.GetAsync($"{ethNode.TrimEnd('/')}/health");
            checks["ethereumNode"] = health.IsSuccessStatusCode ? "reachable" : $"http_{(int)health.StatusCode}";
            if (!health.IsSuccessStatusCode)
            {
                ready = false;
            }
        }
        catch (Exception ex)
        {
            checks["ethereumNode"] = $"unreachable:{ex.Message}";
            ready = false;
        }

        try
        {
            var store = context.RequestServices.GetRequiredService<IFabricCryptoRelayWithdrawalStore>();
            checks["withdrawalStore"] = "registered";
            _ = store;
        }
        catch (Exception ex)
        {
            checks["withdrawalStore"] = $"unavailable:{ex.Message}";
            ready = false;
        }

        return Results.Json(new
        {
            ready,
            service = "Fabric.Data.CryptoRelay",
            checks,
            timestamp = DateTime.UtcNow.ToString("O")
        }, statusCode: ready ? 200 : 503);
    }

    private static object ToSendResponse(FabricCryptoRelayWithdrawalEntity record, string idempotencyKey) => new
    {
        txHash = record.TxHash,
        status = record.Status,
        idempotencyKey,
        timestamp = record.CreatedAt.ToString("O")
    };

    private static bool IsUniqueViolation(DbUpdateException ex)
    {
        return ex.InnerException?.Message.Contains("duplicate", StringComparison.OrdinalIgnoreCase) == true
            || ex.InnerException?.Message.Contains("unique", StringComparison.OrdinalIgnoreCase) == true;
    }

    private static string MapPriority(string? priority) => (priority ?? "medium").ToLowerInvariant() switch
    {
        "low" => "low",
        "high" => "high",
        _ => "medium"
    };

    private static string MaskAddress(string address)
    {
        if (string.IsNullOrWhiteSpace(address) || address.Length < 10)
        {
            return "***";
        }

        return $"{address[..6]}...{address[^4..]}";
    }

    private sealed class FabricCryptoSendRequest
    {
        public string? VaultId { get; set; }
        public string? Cryptocurrency { get; set; }
        public decimal Amount { get; set; }
        public string? DestinationAddress { get; set; }
        public string? Network { get; set; }
        public string? Priority { get; set; }
        public string? Memo { get; set; }
        public string? IdempotencyKey { get; set; }
    }
}
