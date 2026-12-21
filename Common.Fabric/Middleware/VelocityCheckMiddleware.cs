using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Caching.Distributed;
using Common.Fabric.Configuration;
using System.Text.Json;

namespace Common.Fabric.Middleware
{
    public class VelocityCheckMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly IOptionsMonitor<GovernanceOptions> _governanceOptions;
        private readonly IDistributedCache _cache;
        private readonly ILogger<VelocityCheckMiddleware> _logger;

        public VelocityCheckMiddleware(
            RequestDelegate next,
            IOptionsMonitor<GovernanceOptions> governanceOptions,
            IDistributedCache cache,
            ILogger<VelocityCheckMiddleware> logger)
        {
            _next = next;
            _governanceOptions = governanceOptions;
            _cache = cache;
            _logger = logger;
        }

        public async Task InvokeAsync(HttpContext context)
        {
            if (context.Request.Path.StartsWithSegments("/api/transfer") &&
                context.Request.Method == "POST")
            {
                var governance = _governanceOptions.CurrentValue;

                var transferData = await ExtractTransferData(context);

                if (transferData != null)
                {
                    var velocityCheck = await CheckVelocityRules(transferData, governance.Risk.VelocityRules);

                    if (!velocityCheck.IsAllowed)
                    {
                        _logger.LogWarning("Transfer blocked due to velocity rules. Currency: {Currency}, Amount: {Amount}",
                            transferData.Currency, transferData.Amount);

                        context.Response.StatusCode = 429;
                        await context.Response.WriteAsync(JsonSerializer.Serialize(new
                        {
                            error = "Transfer blocked due to velocity limits",
                            reason = velocityCheck.Reason
                        }));
                        return;
                    }
                }
            }

            await _next(context);
        }

        private async Task<TransferData?> ExtractTransferData(HttpContext context)
        {
            return await Task.FromResult<TransferData?>(null);
        }

        private async Task<VelocityCheckResult> CheckVelocityRules(TransferData transfer, List<VelocityRule> rules)
        {
            var applicableRule = rules.FirstOrDefault(r => r.Currency == transfer.Currency);
            if (applicableRule == null)
                return new VelocityCheckResult { IsAllowed = true };

            var cacheKey = $"velocity:{transfer.Currency}:{DateTime.UtcNow:yyyyMMddHH}";
            var cachedData = await _cache.GetStringAsync(cacheKey);

            var velocityData = cachedData != null
                ? JsonSerializer.Deserialize<VelocityData>(cachedData)
                : new VelocityData();

            velocityData.Count++;
            velocityData.TotalAmount += transfer.Amount;

            if (velocityData.Count > applicableRule.MaxCount)
            {
                return new VelocityCheckResult
                {
                    IsAllowed = false,
                    Reason = $"Exceeded maximum transaction count ({applicableRule.MaxCount}) for {transfer.Currency}"
                };
            }

            if (velocityData.TotalAmount > applicableRule.MaxSum)
            {
                return new VelocityCheckResult
                {
                    IsAllowed = false,
                    Reason = $"Exceeded maximum amount ({applicableRule.MaxSum}) for {transfer.Currency}"
                };
            }

            await _cache.SetStringAsync(cacheKey, JsonSerializer.Serialize(velocityData),
                new DistributedCacheEntryOptions
                {
                    AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(applicableRule.WindowMinutes)
                });

            return new VelocityCheckResult { IsAllowed = true };
        }

        private class TransferData
        {
            public string Currency { get; set; } = string.Empty;
            public decimal Amount { get; set; }
        }

        private class VelocityData
        {
            public int Count { get; set; }
            public decimal TotalAmount { get; set; }
        }

        private class VelocityCheckResult
        {
            public bool IsAllowed { get; set; }
            public string Reason { get; set; } = string.Empty;
        }
    }
}
