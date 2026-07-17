using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Services
{
    public class PostmanGeneratorService : IPostmanGeneratorService
    {
        private readonly ILogger<PostmanGeneratorService> _logger;
        private readonly IConfiguration _configuration;

        public PostmanGeneratorService(
            ILogger<PostmanGeneratorService> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
        }

        public async Task<PostmanCollection> GenerateCollectionAsync(string sovereignDomain)
        {
            _logger.LogInformation("Generating Postman collection for: {SovereignDomain}", sovereignDomain);

            var collection = new PostmanCollection
            {
                Info = new PostmanInfo
                {
                    Name = "LICK Sovereign API",
                    PostmanId = "lick-sovereign-api-collection",
                    Schema = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"
                },
                Item = new List<PostmanItem>
                {
                    CreateRegisterSovereignItem(sovereignDomain),
                    CreateCertificateHealthItem(sovereignDomain),
                    CreateHeartbeatItem(sovereignDomain),
                    CreateSettlementTestItem(sovereignDomain)
                }
            };

            return await Task.FromResult(collection);
        }

        public async Task<PostmanEnvironment> GenerateEnvironmentAsync(string sovereignDomain, string jwtToken, string jwksUrl)
        {
            _logger.LogInformation("Generating Postman environment for: {SovereignDomain}", sovereignDomain);

            var environment = new PostmanEnvironment
            {
                Name = "LICK Sovereign Env",
                Values = new List<PostmanVariable>
                {
                    new PostmanVariable { Key = "base_url", Value = $"https://{sovereignDomain}", Enabled = true },
                    new PostmanVariable { Key = "jwt_token", Value = jwtToken, Enabled = true },
                    new PostmanVariable { Key = "jwks_url", Value = jwksUrl, Enabled = true },
                    new PostmanVariable { Key = "certificate_path", Value = "/certs/sovereign.pem", Enabled = true }
                }
            };

            return await Task.FromResult(environment);
        }

        public async Task<string> ExportCollectionAsync(PostmanCollection collection)
        {
            _logger.LogInformation("Exporting Postman collection");

            try
            {
                var json = JsonConvert.SerializeObject(collection, Formatting.Indented);
                return await Task.FromResult(json);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exporting Postman collection");
                throw;
            }
        }

        public async Task<string> ExportEnvironmentAsync(PostmanEnvironment environment)
        {
            _logger.LogInformation("Exporting Postman environment");

            try
            {
                var json = JsonConvert.SerializeObject(environment, Formatting.Indented);
                return await Task.FromResult(json);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error exporting Postman environment");
                throw;
            }
        }

        private PostmanItem CreateRegisterSovereignItem(string sovereignDomain)
        {
            return new PostmanItem
            {
                Name = "1) Register Sovereign",
                Request = new PostmanRequest
                {
                    Method = "POST",
                    Url = "{{base_url}}/sovereign/register",
                    Header = new List<PostmanHeader>
                    {
                        new PostmanHeader { Key = "Authorization", Value = "Bearer {{jwt_token}}" },
                        new PostmanHeader { Key = "Content-Type", Value = "application/json" }
                    },
                    Body = new PostmanBody
                    {
                        Mode = "raw",
                        Raw = $"{{ \"sovereign_name\": \"Example Nation\", \"jwks\": \"{{{{jwks_url}}}}\" }}"
                    }
                },
                Event = new List<PostmanEvent>
                {
                    new PostmanEvent
                    {
                        Listen = "test",
                        Script = new PostmanScript
                        {
                            Exec = new List<string>
                            {
                                "pm.test('Status 200', function () { pm.response.to.have.status(200); });",
                                "pm.test('JWT Exists', function () { pm.expect(pm.environment.get('jwt_token')).to.not.be.undefined; });"
                            }
                        }
                    }
                }
            };
        }

        private PostmanItem CreateCertificateHealthItem(string sovereignDomain)
        {
            return new PostmanItem
            {
                Name = "2) Certificate Health",
                Request = new PostmanRequest
                {
                    Method = "GET",
                    Url = "{{base_url}}/cert/status",
                    Header = new List<PostmanHeader>
                    {
                        new PostmanHeader { Key = "Authorization", Value = "Bearer {{jwt_token}}" }
                    }
                },
                Event = new List<PostmanEvent>
                {
                    new PostmanEvent
                    {
                        Listen = "test",
                        Script = new PostmanScript
                        {
                            Exec = new List<string>
                            {
                                "pm.test('200 OK', ()=>pm.response.to.have.status(200));",
                                "pm.test('Cert is valid', ()=>pm.expect(pm.response.json().expiry_days_left).to.be.above(30));"
                            }
                        }
                    }
                }
            };
        }

        private PostmanItem CreateHeartbeatItem(string sovereignDomain)
        {
            return new PostmanItem
            {
                Name = "3) Heartbeat SLA Check",
                Request = new PostmanRequest
                {
                    Method = "GET",
                    Url = "{{base_url}}/health",
                    Header = new List<PostmanHeader>
                    {
                        new PostmanHeader { Key = "Authorization", Value = "Bearer {{jwt_token}}" }
                    }
                },
                Event = new List<PostmanEvent>
                {
                    new PostmanEvent
                    {
                        Listen = "test",
                        Script = new PostmanScript
                        {
                            Exec = new List<string>
                            {
                                "pm.test('Status 200', ()=>pm.response.to.have.status(200));",
                                "pm.test('Payload OK', ()=>pm.expect(pm.response.text()).to.include('OK'));"
                            }
                        }
                    }
                }
            };
        }

        private PostmanItem CreateSettlementTestItem(string sovereignDomain)
        {
            return new PostmanItem
            {
                Name = "4) Settlement Test",
                Request = new PostmanRequest
                {
                    Method = "POST",
                    Url = "{{base_url}}/settle/test",
                    Header = new List<PostmanHeader>
                    {
                        new PostmanHeader { Key = "Authorization", Value = "Bearer {{jwt_token}}" },
                        new PostmanHeader { Key = "Content-Type", Value = "application/json" }
                    },
                    Body = new PostmanBody
                    {
                        Mode = "raw",
                        Raw = "{ \"amount\": 100, \"currency\": \"USD\" }"
                    }
                },
                Event = new List<PostmanEvent>
                {
                    new PostmanEvent
                    {
                        Listen = "test",
                        Script = new PostmanScript
                        {
                            Exec = new List<string>
                            {
                                "pm.test('200', ()=>pm.response.to.have.status(200));",
                                "pm.test('Valid settlement ID', ()=>pm.expect(pm.response.json().settlement_id).to.exist);"
                            }
                        }
                    }
                }
            };
        }
    }
}
