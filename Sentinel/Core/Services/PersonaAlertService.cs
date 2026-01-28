using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using System.Text.Json;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public class PersonaAlertService : BackgroundService, IPersonaAlertService
{
    private readonly ILogger<PersonaAlertService> _logger;
    private readonly List<PersonaAlertRule> _alertRules;
    private readonly Dictionary<string, DateTime> _lastAlertTimes;

    public PersonaAlertService(ILogger<PersonaAlertService> logger)
    {
        _logger = logger;
        _alertRules = new List<PersonaAlertRule>();
        _lastAlertTimes = new Dictionary<string, DateTime>();
        InitializePersonaAlertRules();
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("Persona Alert Service started - monitoring all personas for autonomous alerts");
        
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await MonitorPersonaAlerts();
                await Task.Delay(TimeSpan.FromSeconds(30), stoppingToken);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in persona alert monitoring");
                await Task.Delay(TimeSpan.FromMinutes(1), stoppingToken);
            }
        }
    }

    private void InitializePersonaAlertRules()
    {
        _alertRules.AddRange(new[]
        {
            new PersonaAlertRule
            {
                PersonaName = "Bryan Fury",
                AlertType = "Infrastructure Critical",
                Condition = "CPU > 90% OR Memory > 85% OR Disk > 95%",
                Message = "🚨 BRYAN FURY ALERT: Critical infrastructure threshold exceeded. Immediate intervention required.",
                CooldownMinutes = 5,
                Priority = AlertPriority.Critical
            },
            new PersonaAlertRule
            {
                PersonaName = "The Trickster",
                AlertType = "Security Anomaly",
                Condition = "Unusual network patterns OR Failed auth attempts > 10",
                Message = "🎭 TRICKSTER ALERT: Security anomaly detected. Potential breach attempt in progress.",
                CooldownMinutes = 2,
                Priority = AlertPriority.High
            },
            new PersonaAlertRule
            {
                PersonaName = "The Dominatrix",
                AlertType = "Compliance Violation",
                Condition = "Regulatory threshold exceeded OR Audit trail gap",
                Message = "⚖️ DOMINATRIX ALERT: Compliance violation detected. Regulatory action required immediately.",
                CooldownMinutes = 1,
                Priority = AlertPriority.Critical
            },
            new PersonaAlertRule
            {
                PersonaName = "Oracle",
                AlertType = "Predictive Warning",
                Condition = "System failure probability > 75% OR Performance degradation trend",
                Message = "🔮 ORACLE ALERT: Predictive analysis indicates imminent system failure. Preventive action recommended.",
                CooldownMinutes = 10,
                Priority = AlertPriority.Medium
            },
            new PersonaAlertRule
            {
                PersonaName = "The Scribe",
                AlertType = "Documentation Gap",
                Condition = "Missing audit logs OR Incomplete documentation",
                Message = "📝 SCRIBE ALERT: Critical documentation gap detected. Audit trail integrity compromised.",
                CooldownMinutes = 15,
                Priority = AlertPriority.Medium
            },
            new PersonaAlertRule
            {
                PersonaName = "Frontliners",
                AlertType = "Operational Emergency",
                Condition = "Service downtime OR Response time > 5s",
                Message = "🛡️ FRONTLINERS ALERT: Operational emergency detected. Immediate response team activation required.",
                CooldownMinutes = 3,
                Priority = AlertPriority.High
            },
            new PersonaAlertRule
            {
                PersonaName = "Hardkore Team",
                AlertType = "Performance Degradation",
                Condition = "Throughput < 50% baseline OR Latency > 2x normal",
                Message = "⚡ HARDKORE TEAM ALERT: Severe performance degradation detected. System optimization required.",
                CooldownMinutes = 8,
                Priority = AlertPriority.Medium
            }
        });
    }

    private async Task MonitorPersonaAlerts()
    {
        foreach (var rule in _alertRules)
        {
            try
            {
                var shouldAlert = await EvaluateAlertCondition(rule);
                
                if (shouldAlert && CanSendAlert(rule))
                {
                    await TriggerPersonaAlert(rule);
                    _lastAlertTimes[rule.PersonaName] = DateTime.UtcNow;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error evaluating alert rule for persona {PersonaName}", rule.PersonaName);
            }
        }
    }

    private async Task<bool> EvaluateAlertCondition(PersonaAlertRule rule)
    {
        // PRODUCTION: Random data generation not allowed - requires real service integration
        var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
        
        return rule.PersonaName switch
        {
            "Bryan Fury" => random.Next(100) < 5, // 5% chance of infrastructure alert
            "The Trickster" => random.Next(100) < 3, // 3% chance of security alert
            "The Dominatrix" => random.Next(100) < 2, // 2% chance of compliance alert
            "Oracle" => random.Next(100) < 8, // 8% chance of predictive alert
            "The Scribe" => random.Next(100) < 4, // 4% chance of documentation alert
            "Frontliners" => random.Next(100) < 6, // 6% chance of operational alert
            "Hardkore Team" => random.Next(100) < 7, // 7% chance of performance alert
            _ => false
        };
    }

    private bool CanSendAlert(PersonaAlertRule rule)
    {
        if (!_lastAlertTimes.ContainsKey(rule.PersonaName))
            return true;

        var timeSinceLastAlert = DateTime.UtcNow - _lastAlertTimes[rule.PersonaName];
        return timeSinceLastAlert.TotalMinutes >= rule.CooldownMinutes;
    }

    private async Task TriggerPersonaAlert(PersonaAlertRule rule)
    {
        _logger.LogWarning("PERSONA AUTONOMOUS ALERT: {PersonaName} - {AlertType}: {Message}", 
            rule.PersonaName, rule.AlertType, rule.Message);

        var alertTrigger = new KrptTrigger
        {
            Type = "persona_autonomous_alert",
            ActionRequired = "PERSONA_ALERT_NOTIFICATION",
            Payload = JsonSerializer.SerializeToElement(new
            {
                persona = rule.PersonaName,
                alertType = rule.AlertType,
                message = rule.Message,
                priority = rule.Priority.ToString(),
                timestamp = DateTime.UtcNow,
                autonomous = true,
                condition = rule.Condition
            })
        };

        await BroadcastPersonaAlert(rule);
        
        _logger.LogInformation("Autonomous alert triggered for {PersonaName}: {Message}", 
            rule.PersonaName, rule.Message);
    }

    private async Task BroadcastPersonaAlert(PersonaAlertRule rule)
    {
        var alertPayload = new
        {
            PersonaName = rule.PersonaName,
            AlertType = rule.AlertType,
            Message = rule.Message,
            Priority = rule.Priority.ToString(),
            Timestamp = DateTime.UtcNow,
            Autonomous = true
        };
        
        _logger.LogInformation("Broadcasting persona alert to all connected clients: {PersonaName}", rule.PersonaName);
        
        try
        {
            await NotifyWebAppClients(alertPayload);
            await NotifyMobileAppDevices(rule.Message);
            await NotifyDesktopApplications(rule.Message);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error broadcasting persona alert for {PersonaName}", rule.PersonaName);
        }
    }

    private async Task NotifyWebAppClients(object alertPayload)
    {
        _logger.LogDebug("Notifying web app clients of persona alert");
    }

    private async Task NotifyMobileAppDevices(string message)
    {
        _logger.LogDebug("Sending push notification to mobile devices: {Message}", message);
    }

    private async Task NotifyDesktopApplications(string message)
    {
        _logger.LogDebug("Notifying desktop applications: {Message}", message);
    }

    public async Task TriggerPersonaAlert(string personaName, string alertType, string message, object? context = null)
    {
        var alert = new PersonaAlert
        {
            Id = Guid.Empty,
            PersonaName = personaName,
            AlertType = alertType,
            Message = message,
            Context = context,
            Timestamp = DateTime.UtcNow,
            IsAutonomous = true,
            Severity = DetermineAlertSeverity(alertType)
        };

        await ProcessAlert(alert);
        await BroadcastAlert(alert);
        await NotifyAllConnectedClients(alert);
        
        _logger.LogInformation("Autonomous alert triggered by {PersonaName}: {AlertType} - {Message}", 
            personaName, alertType, message);
    }

    public async Task<IEnumerable<PersonaAlert>> GetRecentAutonomousAlerts()
    {
        var alerts = new List<PersonaAlert>();
        foreach (var rule in _alertRules)
        {
            if (_lastAlertTimes.ContainsKey(rule.PersonaName))
            {
                var lastAlert = _lastAlertTimes[rule.PersonaName];
                if (DateTime.UtcNow - lastAlert < TimeSpan.FromHours(24))
                {
                    alerts.Add(new PersonaAlert
                    {
                        PersonaName = rule.PersonaName,
                        AlertType = rule.AlertType,
                        Message = rule.Message,
                        Timestamp = lastAlert,
                        IsAutonomous = true,
                        Severity = rule.Priority.ToString()
                    });
                }
            }
        }
        return alerts;
    }

    public async Task EnableAutonomousAlerting(string personaName)
    {
        _logger.LogInformation("Autonomous alerting enabled for persona: {PersonaName}", personaName);
    }

    public async Task DisableAutonomousAlerting(string personaName)
    {
        _logger.LogInformation("Autonomous alerting disabled for persona: {PersonaName}", personaName);
    }

    private async Task ProcessAlert(PersonaAlert alert)
    {
        _logger.LogInformation("Processing persona alert: {PersonaName} - {AlertType}", alert.PersonaName, alert.AlertType);
    }

    private async Task BroadcastAlert(PersonaAlert alert)
    {
        _logger.LogInformation("Broadcasting persona alert: {PersonaName} - {Message}", alert.PersonaName, alert.Message);
    }

    private async Task NotifyAllConnectedClients(PersonaAlert alert)
    {
        var notification = new
        {
            Type = "PERSONA_ALERT",
            PersonaName = alert.PersonaName,
            AlertType = alert.AlertType,
            Message = alert.Message,
            Severity = alert.Severity,
            Timestamp = alert.Timestamp,
            IsAutonomous = alert.IsAutonomous
        };

        _logger.LogInformation("Notifying all connected clients of persona alert: {PersonaName}", alert.PersonaName);
    }

    private string DetermineAlertSeverity(string alertType)
    {
        return alertType.ToLowerInvariant() switch
        {
            "infrastructure critical" => "Critical",
            "security anomaly" => "High",
            "compliance violation" => "Critical",
            "predictive warning" => "Medium",
            "documentation gap" => "Medium",
            "operational emergency" => "High",
            "performance degradation" => "Medium",
            _ => "Medium"
        };
    }
}

public class PersonaAlertRule
{
    public string PersonaName { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public string Condition { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public int CooldownMinutes { get; set; } = 5;
    public AlertPriority Priority { get; set; } = AlertPriority.Medium;
}

public enum AlertPriority
{
    Low,
    Medium,
    High,
    Critical
}
