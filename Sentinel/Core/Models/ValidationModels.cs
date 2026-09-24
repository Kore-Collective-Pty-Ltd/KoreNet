using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class ValidationRule
{
    public string RuleId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Expression { get; set; } = string.Empty;
}

public class ValidationResult
{
    public bool IsValid { get; set; }
    public List<ValidationError> Errors { get; set; } = new();
}

public class ValidationError
{
    public string Field { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
}

public class ValidationContext
{
    public Dictionary<string, object> Data { get; set; } = new();
    public string ContextType { get; set; } = string.Empty;
}

public class BusinessRuleSet
{
    public string RuleSetId { get; set; } = string.Empty;
    public List<ValidationRule> Rules { get; set; } = new();
}

public class ComplianceRuleSet
{
    public string RuleSetId { get; set; } = string.Empty;
    public List<ValidationRule> Rules { get; set; } = new();
}

public class ComplianceViolation
{
    public string RuleId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
}

public class SchemaValidationResult
{
    public bool IsValid { get; set; }
    public List<ValidationError> Errors { get; set; } = new();
}

public class CrossFieldRule
{
    public string RuleId { get; set; } = string.Empty;
    public List<string> Fields { get; set; } = new();
}

public class CrossFieldValidationResult
{
    public bool IsValid { get; set; }
    public List<ValidationError> Errors { get; set; } = new();
}

public class ComplianceValidationResultModel
{
    public bool IsCompliant { get; set; }
    public List<ComplianceViolation> Violations { get; set; } = new();
}
