using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public class ValidationServiceStub : IValidationService
    {
        public Task<ValidationResult> ValidateRequestAsync(dynamic request)
        {
            return Task.FromResult(new ValidationResult { IsValid = true, Errors = new List<string>() });
        }

        public Task<ValidationResult> ValidateResponseAsync(dynamic response)
        {
            return Task.FromResult(new ValidationResult { IsValid = true, Errors = new List<string>() });
        }

        public Task<bool> ValidateBusinessRulesAsync(string ruleSet, dynamic data)
        {
            return Task.FromResult(true);
        }
    }
}
