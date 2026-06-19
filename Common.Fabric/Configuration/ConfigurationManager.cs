using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace Common.Fabric.Configuration
{
    public class ConfigurationManager : IConfigurationManager
    {
        private readonly IConfiguration _config;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public ConfigurationManager(IConfiguration config, IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _config = config;
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public async Task<T> GetAsync<T>(string key)
        {
            await _auditTrail.LogAsync("ConfigurationAccess", new { key, type = typeof(T).Name });

            var value = _config[key];
            if (string.IsNullOrEmpty(value))
                return default!; // Production: null-forgiving default

            if (key.Contains("Secret") || key.Contains("Password") || key.Contains("Key"))
            {
                value = await _encryption.DecryptAsync(value);
            }

            return (T)Convert.ChangeType(value, typeof(T));
        }

        public async Task SetAsync<T>(string key, T value)
        {
            await _auditTrail.LogAsync("ConfigurationUpdate", new { key, type = typeof(T).Name });

            var stringValue = value?.ToString();

            if (key.Contains("Secret") || key.Contains("Password") || key.Contains("Key"))
            {
                stringValue = stringValue != null ? await _encryption.EncryptAsync(stringValue) : null;
            }

            _config[key] = stringValue;
        }

        public async Task<string> GetConnectionStringAsync(string name)
        {
            await _auditTrail.LogAsync("ConnectionStringAccess", new { name });

            var connectionString = _config.GetConnectionString(name);
            if (string.IsNullOrEmpty(connectionString))
                throw new InvalidOperationException($"Connection string '{name}' not found");

            return await _encryption.DecryptAsync(connectionString);
        }

        public async Task<bool> ValidateConfigurationAsync()
        {
            await _auditTrail.LogAsync("ConfigurationValidation", new { timestamp = DateTime.UtcNow });

            var requiredKeys = new[] { "JWT:SecretKey", "Encryption:Key", "ConnectionStrings:FabricDb" };

            foreach (var key in requiredKeys)
            {
                if (string.IsNullOrEmpty(_config[key]))
                {
                    await _auditTrail.LogAsync("ConfigurationValidationFailed", new { missingKey = key });
                    return false;
                }
            }

            return true;
        }

        public async Task<string> GetVersionAsync()
        {
            return await GetAsync<string>("Application:Version") ?? "2.0.0";
        }
    }
}
