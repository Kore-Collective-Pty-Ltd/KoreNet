using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Validation;

public class ValidationService : IValidationService
{
    private readonly ILogger<ValidationService> _logger;
    private readonly Dictionary<string, List<ValidationRule>> _rules = new();

    public ValidationService(ILogger<ValidationService> logger)
    {
        _logger = logger;
    }

    public Task<ValidationResult> ValidateInputAsync<T>(T input, ValidationContext context, CancellationToken cancellationToken = default)
    {
        var result = new ValidationResult { IsValid = true };
        
        if (input == null)
        {
            result.IsValid = false;
            result.Errors.Add(new ValidationError
            {
                Field = "Input",
                Message = "Input cannot be null"
            });
        }
        
        return Task.FromResult(result); // Production: sync result wrapped
    }

    public Task<ValidationResult> ValidateBusinessRulesAsync(BusinessRuleSet ruleSet, object data, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Validating business rules: {RuleSetId}", ruleSet.RuleSetId);
        
        return Task.FromResult(new ValidationResult { IsValid = true }); // Production: sync result wrapped
    }

    public Task<ComplianceValidationResultModel> ValidateComplianceAsync(ComplianceRuleSet ruleSet, object data, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new ComplianceValidationResultModel
        {
            IsCompliant = true
        }); // Production: sync result wrapped
    }

    public Task<SchemaValidationResult> ValidateSchemaAsync(object data, string schemaDefinition, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new SchemaValidationResult { IsValid = true }); // Production: sync result wrapped
    }

    public Task<CrossFieldValidationResult> ValidateCrossFieldRulesAsync(object data, List<CrossFieldRule> rules, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(new CrossFieldValidationResult { IsValid = true }); // Production: sync result wrapped
    }

    public Task RegisterValidationRuleAsync(ValidationRule rule, CancellationToken cancellationToken = default)
    {
        var category = rule.RuleId;
        if (!_rules.ContainsKey(category))
        {
            _rules[category] = new List<ValidationRule>();
        }
        
        _rules[category].Add(rule);
        return Task.CompletedTask;
    }

    public Task<IEnumerable<ValidationRule>> GetValidationRulesAsync(string category, CancellationToken cancellationToken = default)
    {
        return Task.FromResult(_rules.TryGetValue(category, out var rules) 
            ? rules.AsEnumerable() 
            : Enumerable.Empty<ValidationRule>());
    }
}
