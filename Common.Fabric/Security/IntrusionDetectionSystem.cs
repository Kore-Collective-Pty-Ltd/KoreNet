using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Security
{
    public interface IIntrusionDetectionSystem
    {
        Task<bool> AnalyzeRequestAsync(string ip, string endpoint, string userAgent);
        Task<ThreatLevel> GetThreatLevelAsync(string ip);
        Task BlockIpAsync(string ip, TimeSpan duration, string reason);
        Task<bool> IsIpBlockedAsync(string ip);
        Task<SecurityInsight> GetSecurityInsightsAsync();
    }

    public enum ThreatLevel
    {
        None = 0,
        Low = 1,
        Medium = 2,
        High = 3,
        Critical = 4
    }

    public class SecurityInsight
    {
        public int TotalRequests { get; set; }
        public int BlockedRequests { get; set; }
        public int UniqueIps { get; set; }
        public int BlockedIps { get; set; }
        public Dictionary<string, int> TopThreats { get; set; } = new();
        public Dictionary<ThreatLevel, int> ThreatDistribution { get; set; } = new();
    }

    public class IntrusionDetectionSystem : IIntrusionDetectionSystem
    {
        private readonly ILogger<IntrusionDetectionSystem> _logger;
        private readonly IMilitaryGradeSecurity _security;
        private readonly ConcurrentDictionary<string, RequestHistory> _requestHistory = new();
        private readonly ConcurrentDictionary<string, BlockedIp> _blockedIps = new();
        private readonly ConcurrentDictionary<string, ThreatScore> _threatScores = new();

        private const int MAX_REQUESTS_PER_MINUTE = 100;
        private const int MAX_REQUESTS_PER_HOUR = 1000;
        private const int MAX_FAILED_AUTH_ATTEMPTS = 5;
        private const int SUSPICIOUS_USER_AGENT_SCORE = 50;

        public IntrusionDetectionSystem(
            ILogger<IntrusionDetectionSystem> logger,
            IMilitaryGradeSecurity security)
        {
            _logger = logger;
            _security = security;
        }

        public async Task<bool> AnalyzeRequestAsync(string ip, string endpoint, string userAgent)
        {
            if (await IsIpBlockedAsync(ip))
            {
                await _security.LogSecurityEventAsync(
                    "IDS_Blocked_Request",
                    $"IP: {ip}, Endpoint: {endpoint}",
                    SecurityLevel.High
                );
                return false;
            }

            var history = _requestHistory.GetOrAdd(ip, _ => new RequestHistory());
            history.RecordRequest(endpoint, userAgent);

            var threatLevel = await CalculateThreatScoreAsync(ip, endpoint, userAgent, history);
            
            if (threatLevel >= ThreatLevel.High)
            {
                await BlockIpAsync(
                    ip,
                    TimeSpan.FromHours(1),
                    $"Threat level: {threatLevel}"
                );

                await _security.LogSecurityEventAsync(
                    "IDS_Auto_Block",
                    $"IP: {ip}, ThreatLevel: {threatLevel}, Endpoint: {endpoint}",
                    SecurityLevel.Critical
                );

                return false;
            }

            if (threatLevel >= ThreatLevel.Medium)
            {
                await _security.LogSecurityEventAsync(
                    "IDS_Warning",
                    $"IP: {ip}, ThreatLevel: {threatLevel}, Endpoint: {endpoint}",
                    SecurityLevel.High
                );
            }

            return true;
        }

        private async Task<ThreatLevel> CalculateThreatScoreAsync(
            string ip,
            string endpoint,
            string userAgent,
            RequestHistory history)
        {
            var score = 0;

            if (history.RequestsInLastMinute > MAX_REQUESTS_PER_MINUTE)
            {
                score += 100;
                await _security.LogSecurityEventAsync(
                    "Rate_Limit_Exceeded",
                    $"IP: {ip}, Requests: {history.RequestsInLastMinute}/min",
                    SecurityLevel.High
                );
            }

            if (history.RequestsInLastHour > MAX_REQUESTS_PER_HOUR)
            {
                score += 75;
            }

            if (history.FailedAuthAttempts >= MAX_FAILED_AUTH_ATTEMPTS)
            {
                score += 150;
                await _security.LogSecurityEventAsync(
                    "Brute_Force_Detected",
                    $"IP: {ip}, Failed attempts: {history.FailedAuthAttempts}",
                    SecurityLevel.Critical
                );
            }

            if (IsSuspiciousUserAgent(userAgent))
            {
                score += SUSPICIOUS_USER_AGENT_SCORE;
            }

            if (IsSQLInjectionAttempt(endpoint))
            {
                score += 200;
                await _security.LogSecurityEventAsync(
                    "SQL_Injection_Attempt",
                    $"IP: {ip}, Endpoint: {endpoint}",
                    SecurityLevel.Critical
                );
            }

            if (IsPathTraversalAttempt(endpoint))
            {
                score += 200;
                await _security.LogSecurityEventAsync(
                    "Path_Traversal_Attempt",
                    $"IP: {ip}, Endpoint: {endpoint}",
                    SecurityLevel.Critical
                );
            }

            if (history.UniqueEndpoints.Count > 50)
            {
                score += 30;
            }

            _threatScores.AddOrUpdate(
                ip,
                new ThreatScore { Score = score, LastUpdated = DateTime.UtcNow },
                (_, existing) => new ThreatScore { Score = score, LastUpdated = DateTime.UtcNow }
            );

            return score switch
            {
                >= 200 => ThreatLevel.Critical,
                >= 100 => ThreatLevel.High,
                >= 50 => ThreatLevel.Medium,
                >= 25 => ThreatLevel.Low,
                _ => ThreatLevel.None
            };
        }

        public async Task<ThreatLevel> GetThreatLevelAsync(string ip)
        {
            if (_threatScores.TryGetValue(ip, out var threatScore))
            {
                return threatScore.Score switch
                {
                    >= 200 => ThreatLevel.Critical,
                    >= 100 => ThreatLevel.High,
                    >= 50 => ThreatLevel.Medium,
                    >= 25 => ThreatLevel.Low,
                    _ => ThreatLevel.None
                };
            }

            return await Task.FromResult(ThreatLevel.None);
        }

        public async Task BlockIpAsync(string ip, TimeSpan duration, string reason)
        {
            var blockExpiry = DateTime.UtcNow.Add(duration);
            _blockedIps.AddOrUpdate(
                ip,
                new BlockedIp { Reason = reason, BlockedUntil = blockExpiry },
                (_, existing) => new BlockedIp { Reason = reason, BlockedUntil = blockExpiry }
            );

            await _security.LogSecurityEventAsync(
                "IP_Blocked",
                $"IP: {ip}, Duration: {duration.TotalMinutes}min, Reason: {reason}",
                SecurityLevel.Critical
            );
        }

        public async Task<bool> IsIpBlockedAsync(string ip)
        {
            if (_blockedIps.TryGetValue(ip, out var blockedIp))
            {
                if (DateTime.UtcNow < blockedIp.BlockedUntil)
                {
                    return true;
                }
                
                _blockedIps.TryRemove(ip, out _);
            }

            return await Task.FromResult(false);
        }

        public async Task<SecurityInsight> GetSecurityInsightsAsync()
        {
            var insight = new SecurityInsight
            {
                TotalRequests = _requestHistory.Values.Sum(h => h.TotalRequests),
                BlockedIps = _blockedIps.Count(b => DateTime.UtcNow < b.Value.BlockedUntil),
                UniqueIps = _requestHistory.Count
            };

            foreach (var threat in _threatScores.Values.GroupBy(t => GetThreatLevel(t.Score)))
            {
                insight.ThreatDistribution[threat.Key] = threat.Count();
            }

            return await Task.FromResult(insight);
        }

        private ThreatLevel GetThreatLevel(int score)
        {
            return score switch
            {
                >= 200 => ThreatLevel.Critical,
                >= 100 => ThreatLevel.High,
                >= 50 => ThreatLevel.Medium,
                >= 25 => ThreatLevel.Low,
                _ => ThreatLevel.None
            };
        }

        private bool IsSuspiciousUserAgent(string userAgent)
        {
            if (string.IsNullOrEmpty(userAgent))
                return true;

            var suspiciousPatterns = new[]
            {
                "sqlmap", "nikto", "nmap", "masscan", "metasploit",
                "curl", "wget", "python-requests", "bot", "crawler"
            };

            return suspiciousPatterns.Any(p => 
                userAgent.ToLower().Contains(p.ToLower()));
        }

        private bool IsSQLInjectionAttempt(string endpoint)
        {
            var sqlPatterns = new[]
            {
                "union select", "drop table", "'; --", "or 1=1",
                "exec(", "execute(", "<script", "javascript:"
            };

            return sqlPatterns.Any(p => 
                endpoint.ToLower().Contains(p.ToLower()));
        }

        private bool IsPathTraversalAttempt(string endpoint)
        {
            return endpoint.Contains("../") || 
                   endpoint.Contains("..\\") ||
                   endpoint.Contains("%2e%2e");
        }
    }

    public class RequestHistory
    {
        private readonly List<DateTime> _requests = new();
        private readonly HashSet<string> _endpoints = new();
        
        public int FailedAuthAttempts { get; set; }
        public int TotalRequests => _requests.Count;
        public HashSet<string> UniqueEndpoints => _endpoints;

        public int RequestsInLastMinute => 
            _requests.Count(r => r > DateTime.UtcNow.AddMinutes(-1));

        public int RequestsInLastHour => 
            _requests.Count(r => r > DateTime.UtcNow.AddHours(-1));

        public void RecordRequest(string endpoint, string userAgent)
        {
            _requests.Add(DateTime.UtcNow);
            _endpoints.Add(endpoint);

            _requests.RemoveAll(r => r < DateTime.UtcNow.AddHours(-24));
        }
    }

    public class BlockedIp
    {
        public string Reason { get; set; } = string.Empty;
        public DateTime BlockedUntil { get; set; }
    }

    public class ThreatScore
    {
        public int Score { get; set; }
        public DateTime LastUpdated { get; set; }
    }
}
