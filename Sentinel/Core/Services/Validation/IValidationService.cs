using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services.Validation;

public interface IValidationService
{
    Task<ValidationResult> ValidateInputAsync<T>(T input, ValidationContext context, CancellationToken cancellationToken = default);
    Task<ValidationResult> ValidateBusinessRulesAsync(BusinessRuleSet ruleSet, object data, CancellationToken cancellationToken = default);
    Task<ComplianceValidationResultModel> ValidateComplianceAsync(ComplianceRuleSet ruleSet, object data, CancellationToken cancellationToken = default);
    Task<SchemaValidationResult> ValidateSchemaAsync(object data, string schemaDefinition, CancellationToken cancellationToken = default);
    Task<CrossFieldValidationResult> ValidateCrossFieldRulesAsync(object data, List<CrossFieldRule> rules, CancellationToken cancellationToken = default);
    Task RegisterValidationRuleAsync(ValidationRule rule, CancellationToken cancellationToken = default);
    Task<IEnumerable<ValidationRule>> GetValidationRulesAsync(string category, CancellationToken cancellationToken = default);
}
