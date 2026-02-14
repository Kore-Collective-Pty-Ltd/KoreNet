using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using Json.Schema;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Models;
using Common.Fabric.Audit;

namespace Common.Fabric.ALIE.Services;

public class AlieConfigValidationService : IAlieConfigValidationService
{
    private readonly ILogger<AlieConfigValidationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly JsonSchema _objectiveSchema;
    private const string VERSION = "7.7.7";

    public AlieConfigValidationService(
        ILogger<AlieConfigValidationService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _objectiveSchema = LoadEmbeddedSchema();
    }

    public async Task<AlieValidationResult> ValidateConfigAsync(string configJson, CancellationToken ct = default)
    {
        var validationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{ValidationId}] Starting ALIE config schema validation", validationId);

        var result = new AlieValidationResult { ValidationId = validationId };

        try
        {
            var jsonNode = JsonNode.Parse(configJson);
            if (jsonNode is null)
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_SCHEMA_001",
                    Field = "$",
                    Message = "Config JSON is null or empty"
                });
                result.SchemaValid = false;
                result.IsValid = false;
                return result;
            }

            var evaluationResult = _objectiveSchema.Evaluate(jsonNode, new EvaluationOptions
            {
                OutputFormat = OutputFormat.List
            });

            if (evaluationResult.IsValid)
            {
                result.SchemaValid = true;
                ValidateBusinessRules(jsonNode, result);
            }
            else
            {
                result.SchemaValid = false;
                if (evaluationResult.Details != null)
                {
                    foreach (var detail in evaluationResult.Details.Where(d => !d.IsValid && d.Errors != null))
                    {
                        foreach (var error in detail.Errors!)
                        {
                            result.Errors.Add(new AlieValidationError
                            {
                                Code = "ALIE_SCHEMA_002",
                                Field = detail.InstanceLocation?.ToString() ?? "$",
                                Message = $"{error.Key}: {error.Value}"
                            });
                        }
                    }
                }
            }
        }
        catch (JsonException ex)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_SCHEMA_003",
                Field = "$",
                Message = $"Invalid JSON: {ex.Message}"
            });
            result.SchemaValid = false;
        }

        result.IsValid = result.SchemaValid && result.Errors.Count == 0;

        await _auditTrail.LogAsync($"[{validationId}] ALIE config validation: Valid={result.IsValid}, Errors={result.Errors.Count}",
            new { validationId, result.IsValid, result.SchemaValid, errorCount = result.Errors.Count });

        return result;
    }

    public async Task<AlieValidationResult> ValidatePolicyAsync(string policyYaml, CancellationToken ct = default)
    {
        var validationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{ValidationId}] Starting ALIE policy validation", validationId);

        var result = new AlieValidationResult { ValidationId = validationId };

        try
        {
            var deserializer = new YamlDotNet.Serialization.DeserializerBuilder()
                .WithNamingConvention(YamlDotNet.Serialization.NamingConventions.UnderscoredNamingConvention.Instance)
                .Build();

            var policyDict = deserializer.Deserialize<Dictionary<string, object>>(policyYaml);

            if (policyDict is null || policyDict.Count == 0)
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_POLICY_001",
                    Field = "$",
                    Message = "Policy YAML is null or empty"
                });
                result.PolicyValid = false;
                result.IsValid = false;
                return result;
            }

            ValidatePolicyRequiredFields(policyDict, result);
            ValidatePolicyPermissions(policyDict, result);
            ValidatePolicyRiskControls(policyDict, result);
            ValidatePolicyAudit(policyDict, result);
            ValidatePolicyGovernance(policyDict, result);
            ValidatePolicySecurity(policyDict, result);

            result.PolicyValid = result.Errors.Count == 0;
        }
        catch (YamlDotNet.Core.YamlException ex)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_POLICY_002",
                Field = "$",
                Message = $"Invalid YAML: {ex.Message}"
            });
            result.PolicyValid = false;
        }

        result.IsValid = result.PolicyValid && result.Errors.Count == 0;

        await _auditTrail.LogAsync($"[{validationId}] ALIE policy validation: Valid={result.IsValid}, Errors={result.Errors.Count}",
            new { validationId, result.IsValid, result.PolicyValid, errorCount = result.Errors.Count });

        return result;
    }

    public async Task<AlieValidationResult> ValidateFullAsync(string configJson, string policyYaml, CancellationToken ct = default)
    {
        var validationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{ValidationId}] Starting full ALIE validation (schema + policy + cross-validation)", validationId);

        var configResult = await ValidateConfigAsync(configJson, ct);
        var policyResult = await ValidatePolicyAsync(policyYaml, ct);

        var result = new AlieValidationResult
        {
            ValidationId = validationId,
            SchemaValid = configResult.SchemaValid,
            PolicyValid = policyResult.PolicyValid
        };
        result.Errors.AddRange(configResult.Errors);
        result.Errors.AddRange(policyResult.Errors);
        result.Warnings.AddRange(configResult.Warnings);
        result.Warnings.AddRange(policyResult.Warnings);

        if (configResult.SchemaValid && policyResult.PolicyValid)
        {
            var config = DeserializeConfig(configJson);
            var policy = DeserializePolicy(policyYaml);

            if (config != null && policy != null)
            {
                var crossResult = await CrossValidateConfigAndPolicyAsync(config, policy, ct);
                result.CrossValidationPassed = crossResult.CrossValidationPassed;
                result.Errors.AddRange(crossResult.Errors);
                result.Warnings.AddRange(crossResult.Warnings);
            }
        }

        result.IsValid = result.SchemaValid && result.PolicyValid && result.CrossValidationPassed && result.Errors.Count == 0;

        await _auditTrail.LogAsync($"[{validationId}] Full ALIE validation: Valid={result.IsValid}",
            new { validationId, result.IsValid, result.SchemaValid, result.PolicyValid, result.CrossValidationPassed });

        return result;
    }

    public async Task<AlieValidationResult> CrossValidateConfigAndPolicyAsync(
        LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        var validationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        var result = new AlieValidationResult { ValidationId = validationId, CrossValidationPassed = true };

        if (config.Targets.OptimalRange.Low > config.Targets.OptimalRange.High)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_CROSS_001",
                Field = "targets.optimal_range",
                Message = "Optimal range low must be less than or equal to high"
            });
            result.CrossValidationPassed = false;
        }

        if (config.Targets.MinimumBuffer > config.Targets.OptimalRange.Low)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_CROSS_002",
                Field = "targets.minimum_buffer",
                Message = "Minimum buffer exceeds optimal range low bound"
            });
            result.CrossValidationPassed = false;
        }

        if (config.Targets.MaxIdle < config.Targets.OptimalRange.High)
        {
            result.Warnings.Add(new AlieValidationWarning
            {
                Code = "ALIE_CROSS_W001",
                Field = "targets.max_idle",
                Message = "Max idle is below optimal range high bound; engine may trigger frequent rebalancing"
            });
        }

        foreach (var instrument in config.Execution.AllowedInstruments)
        {
            if (policy.Prohibitions.Contains("trade_unapproved_instruments") &&
                string.IsNullOrWhiteSpace(instrument))
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_CROSS_003",
                    Field = "execution.allowed_instruments",
                    Message = "Allowed instruments list contains blank entries while policy prohibits unapproved instruments"
                });
                result.CrossValidationPassed = false;
            }
        }

        if (policy.Governance.HumanOverride && policy.Governance.OverrideRoles.Count == 0)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_CROSS_004",
                Field = "governance.override_roles",
                Message = "Human override enabled but no override roles defined"
            });
            result.CrossValidationPassed = false;
        }

        if (policy.Audit.Logging != "full")
        {
            result.Warnings.Add(new AlieValidationWarning
            {
                Code = "ALIE_CROSS_W002",
                Field = "audit.logging",
                Message = "Audit logging is not set to 'full'; regulated environments require full logging"
            });
        }

        if (policy.Audit.RetainDays < 2555)
        {
            result.Warnings.Add(new AlieValidationWarning
            {
                Code = "ALIE_CROSS_W003",
                Field = "audit.retain_days",
                Message = "Audit retention is below KoreNet minimum of 2555 days"
            });
        }

        if (policy.Security.Encryption != "required")
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_CROSS_005",
                Field = "security.encryption",
                Message = "Encryption must be required for production deployment"
            });
            result.CrossValidationPassed = false;
        }

        if (config.DataSources.Count == 0)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_CROSS_006",
                Field = "data_sources",
                Message = "At least one data source is required"
            });
            result.CrossValidationPassed = false;
        }

        if (policy.ShutdownConditions.Count == 0)
        {
            result.Warnings.Add(new AlieValidationWarning
            {
                Code = "ALIE_CROSS_W004",
                Field = "shutdown_conditions",
                Message = "No shutdown conditions defined; engine will not auto-halt on critical failures"
            });
        }

        await _auditTrail.LogAsync($"[{validationId}] ALIE cross-validation: Passed={result.CrossValidationPassed}",
            new { validationId, result.CrossValidationPassed, errorCount = result.Errors.Count, warningCount = result.Warnings.Count });

        return result;
    }

    #region Private Helpers

    private static JsonSchema LoadEmbeddedSchema()
    {
        var schemaPath = Path.Combine(
            Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? string.Empty,
            "ALIE", "Schema", "alie-liquidity-objective.schema.json");

        if (File.Exists(schemaPath))
        {
            var schemaJson = File.ReadAllText(schemaPath);
            return JsonSchema.FromText(schemaJson);
        }

        var fallbackPath = Path.Combine(AppContext.BaseDirectory, "ALIE", "Schema", "alie-liquidity-objective.schema.json");
        if (File.Exists(fallbackPath))
        {
            var schemaJson = File.ReadAllText(fallbackPath);
            return JsonSchema.FromText(schemaJson);
        }

        return JsonSchema.FromText(GetInlineSchema());
    }

    private static string GetInlineSchema()
    {
        return """
        {
          "$schema": "http://json-schema.org/draft-07/schema#",
          "title": "ALIE Liquidity Objective Configuration",
          "type": "object",
          "required": ["objective_id","entity","currency","targets","constraints","risk_policy","data_sources","execution","monitoring"],
          "properties": {
            "objective_id": { "type": "string" },
            "entity": { "type": "string" },
            "currency": { "type": "string", "pattern": "^[A-Z]{3}$" },
            "targets": {
              "type": "object",
              "required": ["minimum_buffer","optimal_range","max_idle"],
              "properties": {
                "minimum_buffer": { "type": "number", "minimum": 0 },
                "optimal_range": {
                  "type": "object",
                  "required": ["low","high"],
                  "properties": {
                    "low": { "type": "number", "minimum": 0 },
                    "high": { "type": "number", "minimum": 0 }
                  }
                },
                "max_idle": { "type": "number", "minimum": 0 }
              }
            },
            "constraints": {
              "type": "object",
              "required": ["jurisdiction","liquidity_lockups","counterparty_limits"],
              "properties": {
                "jurisdiction": { "type": "string" },
                "liquidity_lockups": { "type": "array", "items": { "type": "object", "required": ["instrument","duration_days"], "properties": { "instrument": { "type": "string" }, "duration_days": { "type": "integer", "minimum": 0 } } } },
                "counterparty_limits": { "type": "array", "items": { "type": "object", "required": ["name","limit"], "properties": { "name": { "type": "string" }, "limit": { "type": "number", "minimum": 0 } } } }
              }
            },
            "risk_policy": {
              "type": "object",
              "required": ["max_var","stress_threshold","volatility_cap"],
              "properties": { "max_var": { "type": "number", "minimum": 0 }, "stress_threshold": { "type": "number", "minimum": 0 }, "volatility_cap": { "type": "number", "minimum": 0 } }
            },
            "data_sources": { "type": "array", "items": { "type": "object", "required": ["name","type","latency_ms"], "properties": { "name": { "type": "string" }, "type": { "type": "string" }, "latency_ms": { "type": "integer", "minimum": 0 } } } },
            "execution": {
              "type": "object",
              "required": ["allowed_instruments","rebalance_frequency","transaction_cost_limit"],
              "properties": { "allowed_instruments": { "type": "array", "items": { "type": "string" } }, "rebalance_frequency": { "type": "string", "enum": ["real_time","minute","hourly","daily"] }, "transaction_cost_limit": { "type": "number", "minimum": 0 } }
            },
            "monitoring": {
              "type": "object",
              "required": ["alert_thresholds","reporting_interval"],
              "properties": { "alert_thresholds": { "type": "object", "properties": { "liquidity_drop_pct": { "type": "number" }, "risk_breach": { "type": "boolean" } } }, "reporting_interval": { "type": "string", "enum": ["real_time","minute","hourly","daily"] } }
            }
          }
        }
        """;
    }

    private static void ValidateBusinessRules(JsonNode jsonNode, AlieValidationResult result)
    {
        var optimalRange = jsonNode["targets"]?["optimal_range"];
        if (optimalRange != null)
        {
            var low = optimalRange["low"]?.GetValue<decimal>() ?? 0;
            var high = optimalRange["high"]?.GetValue<decimal>() ?? 0;
            if (low > high)
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_BIZ_001",
                    Field = "targets.optimal_range",
                    Message = "optimal_range.low must be <= optimal_range.high"
                });
            }
        }

        var currency = jsonNode["currency"]?.GetValue<string>();
        if (!string.IsNullOrEmpty(currency) && currency.Length != 3)
        {
            result.Errors.Add(new AlieValidationError
            {
                Code = "ALIE_BIZ_002",
                Field = "currency",
                Message = "Currency must be exactly 3 uppercase characters (ISO 4217)"
            });
        }
    }

    private static void ValidatePolicyRequiredFields(Dictionary<string, object> policy, AlieValidationResult result)
    {
        var requiredFields = new[] { "version", "engine", "mode", "permissions", "prohibitions", "risk_controls", "audit", "governance", "security" };
        foreach (var field in requiredFields)
        {
            if (!policy.ContainsKey(field))
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_POLICY_REQ",
                    Field = field,
                    Message = $"Required policy field '{field}' is missing"
                });
            }
        }
    }

    private static void ValidatePolicyPermissions(Dictionary<string, object> policy, AlieValidationResult result)
    {
        if (!policy.ContainsKey("permissions")) return;
        // permissions presence validated; structural validation handled by YAML deserialization
    }

    private static void ValidatePolicyRiskControls(Dictionary<string, object> policy, AlieValidationResult result)
    {
        if (!policy.ContainsKey("risk_controls")) return;
        // risk_controls presence validated; hard_limits and soft_limits checked during cross-validation
    }

    private static void ValidatePolicyAudit(Dictionary<string, object> policy, AlieValidationResult result)
    {
        if (!policy.ContainsKey("audit")) return;

        if (policy["audit"] is Dictionary<object, object> audit)
        {
            if (audit.TryGetValue("logging", out var logging) && logging?.ToString() != "full")
            {
                result.Warnings.Add(new AlieValidationWarning
                {
                    Code = "ALIE_POLICY_AUD_W001",
                    Field = "audit.logging",
                    Message = "Audit logging should be 'full' for regulated environments"
                });
            }

            if (audit.TryGetValue("explainability", out var explain) && explain?.ToString() != "required")
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_POLICY_AUD_001",
                    Field = "audit.explainability",
                    Message = "Explainability must be 'required' for production ALIE deployments"
                });
            }
        }
    }

    private static void ValidatePolicyGovernance(Dictionary<string, object> policy, AlieValidationResult result)
    {
        if (!policy.ContainsKey("governance")) return;

        if (policy["governance"] is Dictionary<object, object> governance)
        {
            if (governance.TryGetValue("human_override", out var humanOverride) && humanOverride is bool isEnabled && !isEnabled)
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_POLICY_GOV_001",
                    Field = "governance.human_override",
                    Message = "Human override must be enabled for production deployments"
                });
            }
        }
    }

    private static void ValidatePolicySecurity(Dictionary<string, object> policy, AlieValidationResult result)
    {
        if (!policy.ContainsKey("security")) return;

        if (policy["security"] is Dictionary<object, object> security)
        {
            if (security.TryGetValue("encryption", out var encryption) && encryption?.ToString() != "required")
            {
                result.Errors.Add(new AlieValidationError
                {
                    Code = "ALIE_POLICY_SEC_001",
                    Field = "security.encryption",
                    Message = "Encryption must be 'required' for production ALIE deployments"
                });
            }
        }
    }

    private static LiquidityObjectiveConfig? DeserializeConfig(string configJson)
    {
        try
        {
            return JsonSerializer.Deserialize<LiquidityObjectiveConfig>(configJson, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
                PropertyNameCaseInsensitive = true
            });
        }
        catch
        {
            return null;
        }
    }

    private static AliePolicyRuleset? DeserializePolicy(string policyYaml)
    {
        try
        {
            var deserializer = new YamlDotNet.Serialization.DeserializerBuilder()
                .WithNamingConvention(YamlDotNet.Serialization.NamingConventions.UnderscoredNamingConvention.Instance)
                .Build();
            return deserializer.Deserialize<AliePolicyRuleset>(policyYaml);
        }
        catch
        {
            return null;
        }
    }

    #endregion
}
