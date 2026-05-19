using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Security
{
    public sealed class ZeroTrustIpAllowlist : IZeroTrustIpAllowlist
    {
        private readonly ILogger<ZeroTrustIpAllowlist> _logger;
        private readonly string[] _allowedIps;
        private readonly string[] _trustedCidrs;
        private readonly ConcurrentDictionary<string, byte> _dynamic = new(StringComparer.OrdinalIgnoreCase);

        public ZeroTrustIpAllowlist(IConfiguration configuration, ILogger<ZeroTrustIpAllowlist> logger)
        {
            _logger = logger;
            _allowedIps = configuration.GetSection("ZeroTrust:AllowedIPs").Get<string[]>() ?? Array.Empty<string>();
            _trustedCidrs = configuration.GetSection("ZeroTrust:TrustedCIDRs").Get<string[]>()
                ?? new[] { "10.224.0.0/16", "10.0.0.0/16", "10.244.0.0/16" };

            foreach (var entry in _allowedIps.Concat(_trustedCidrs))
            {
                if (string.IsNullOrWhiteSpace(entry) || entry.Contains('/'))
                    continue;
                _dynamic.TryAdd(entry.Trim(), 0);
            }
        }

        public bool IsAllowed(IPAddress? clientIp)
        {
            if (clientIp == null)
                return false;

            if (clientIp.IsIPv4MappedToIPv6)
                clientIp = clientIp.MapToIPv4();

            var ipText = clientIp.ToString();
            if (_dynamic.ContainsKey(ipText))
                return true;

            foreach (var allowed in _allowedIps)
            {
                if (string.IsNullOrWhiteSpace(allowed))
                    continue;
                if (allowed.Contains('/'))
                {
                    if (IsInCidr(clientIp, allowed))
                        return true;
                }
                else if (string.Equals(allowed.Trim(), ipText, StringComparison.OrdinalIgnoreCase))
                {
                    return true;
                }
            }

            foreach (var cidr in _trustedCidrs)
            {
                if (IsInCidr(clientIp, cidr))
                    return true;
            }

            return false;
        }

        public bool TryRegister(string ipAddress, string? registeredBy, out string message)
        {
            if (string.IsNullOrWhiteSpace(ipAddress))
            {
                message = "ipAddress is required";
                return false;
            }

            if (!IPAddress.TryParse(ipAddress.Trim(), out var parsed))
            {
                message = $"Invalid IP address: {ipAddress}";
                return false;
            }

            var normalized = parsed.IsIPv4MappedToIPv6 ? parsed.MapToIPv4().ToString() : parsed.ToString();
            _dynamic[normalized] = 0;
            _logger.LogInformation(
                "ZeroTrust: registered IP {Ip} by {Actor} (dynamic allowlist)",
                normalized,
                registeredBy ?? "unknown");

            message = $"Registered {normalized}";
            return true;
        }

        public IReadOnlyCollection<string> GetAllowedEntries()
            => _dynamic.Keys.OrderBy(k => k, StringComparer.OrdinalIgnoreCase).ToArray();

        private static bool IsInCidr(IPAddress clientIp, string cidr)
        {
            var parts = cidr.Split('/');
            if (parts.Length != 2)
                return false;
            if (!IPAddress.TryParse(parts[0], out var network))
                return false;
            if (!int.TryParse(parts[1], out var prefixLen))
                return false;

            var ipBytes = clientIp.GetAddressBytes();
            var netBytes = network.GetAddressBytes();
            if (netBytes.Length != ipBytes.Length)
                return false;

            var bitsLeft = prefixLen;
            for (var i = 0; i < netBytes.Length && bitsLeft > 0; i++)
            {
                var mask = (byte)(bitsLeft >= 8 ? 0xFF : (0xFF << (8 - bitsLeft)));
                if ((ipBytes[i] & mask) != (netBytes[i] & mask))
                    return false;
                bitsLeft -= 8;
            }

            return true;
        }
    }
}
