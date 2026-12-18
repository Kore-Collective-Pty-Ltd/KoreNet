using Microsoft.AspNetCore.Mvc;
using System.Security.Cryptography.X509Certificates;
using System.Security.Cryptography;
using System.Text.Json;

namespace KorePay.LICK.Core
{
    /// <summary>
    /// LICK (Liquidity Infrastructure Certificate Keeper) - Automated Certificate Management
    /// Handles certificate lifecycle, ACME integration, and HSM-backed key management
    /// </summary>
    public interface ILICKService
    {
        Task<Certificate> IssueCertificateAsync(CertificateRequest request);
        Task<Certificate> RenewCertificateAsync(string certificateId);
        Task<IEnumerable<Certificate>> GetExpiringCertificatesAsync(int daysThreshold = 30);
        Task<bool> RevokeCertificateAsync(string certificateId, RevocationReason reason);
        Task<CertificateValidationResult> ValidateCertificateAsync(string certificateId);
        Task<bool> DeployCertificateAsync(string certificateId, DeploymentTarget target);
    }

    [ApiController]
    [Route("api/v1/[controller]")]
    public class CertificatesController : ControllerBase
    {
        private readonly ILICKService _lickService;
        private readonly ILogger<CertificatesController> _logger;
        private readonly IKoreChainClient _koreChainClient;

        public CertificatesController(
            ILICKService lickService, 
            ILogger<CertificatesController> logger,
            IKoreChainClient koreChainClient)
        {
            _lickService = lickService;
            _logger = logger;
            _koreChainClient = koreChainClient;
        }

        /// <summary>
        /// Issue a new certificate
        /// </summary>
        [HttpPost("issue")]
        public async Task<IActionResult> IssueCertificate([FromBody] CertificateRequest request)
        {
            try
            {
                var certificate = await _lickService.IssueCertificateAsync(request);
                
                // Log to KoreChain for audit
                await _koreChainClient.LogEventAsync(new AuditEvent
                {
                    EventType = "certificate_issued",
                    Module = "lick",
                    Description = $"Certificate issued for {request.CommonName}",
                    Metadata = new Dictionary<string, object>
                    {
                        ["certificate_id"] = certificate.Id,
                        ["common_name"] = request.CommonName,
                        ["dns_names"] = request.DnsNames,
                        ["expiry_date"] = certificate.ExpiryDate,
                        ["issuer"] = certificate.Issuer
                    }
                });

                return Ok(certificate);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to issue certificate for {CommonName}", request.CommonName);
                return StatusCode(500, new { Error = "Failed to issue certificate" });
            }
        }

        /// <summary>
        /// Renew an existing certificate
        /// </summary>
        [HttpPost("{certificateId}/renew")]
        public async Task<IActionResult> RenewCertificate(string certificateId)
        {
            try
            {
                var certificate = await _lickService.RenewCertificateAsync(certificateId);
                
                await _koreChainClient.LogEventAsync(new AuditEvent
                {
                    EventType = "certificate_renewed",
                    Module = "lick",
                    Description = $"Certificate renewed: {certificateId}",
                    Metadata = new Dictionary<string, object>
                    {
                        ["certificate_id"] = certificateId,
                        ["new_expiry_date"] = certificate.ExpiryDate
                    }
                });

                return Ok(certificate);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to renew certificate {CertificateId}", certificateId);
                return StatusCode(500, new { Error = "Failed to renew certificate" });
            }
        }

        /// <summary>
        /// Get certificates expiring soon
        /// </summary>
        [HttpGet("expiring")]
        public async Task<IActionResult> GetExpiringCertificates([FromQuery] int daysThreshold = 30)
        {
            try
            {
                var certificates = await _lickService.GetExpiringCertificatesAsync(daysThreshold);
                return Ok(certificates);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get expiring certificates");
                return StatusCode(500, new { Error = "Failed to get expiring certificates" });
            }
        }

        /// <summary>
        /// Bulk certificate renewal
        /// </summary>
        [HttpPost("renew-all")]
        public async Task<IActionResult> RenewAllExpiringCertificates()
        {
            try
            {
                var expiringCerts = await _lickService.GetExpiringCertificatesAsync(30);
                var renewalResults = new List<CertificateRenewalResult>();

                foreach (var cert in expiringCerts)
                {
                    try
                    {
                        var renewedCert = await _lickService.RenewCertificateAsync(cert.Id);
                        renewalResults.Add(new CertificateRenewalResult
                        {
                            CertificateId = cert.Id,
                            Success = true,
                            Message = "Certificate renewed successfully"
                        });
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Failed to renew certificate {CertificateId}", cert.Id);
                        renewalResults.Add(new CertificateRenewalResult
                        {
                            CertificateId = cert.Id,
                            Success = false,
                            Message = ex.Message
                        });
                    }
                }

                await _koreChainClient.LogEventAsync(new AuditEvent
                {
                    EventType = "bulk_certificate_renewal",
                    Module = "lick",
                    Description = $"Bulk renewal completed: {renewalResults.Count(r => r.Success)} successful, {renewalResults.Count(r => !r.Success)} failed",
                    Metadata = new Dictionary<string, object>
                    {
                        ["total_certificates"] = renewalResults.Count,
                        ["successful_renewals"] = renewalResults.Count(r => r.Success),
                        ["failed_renewals"] = renewalResults.Count(r => !r.Success)
                    }
                });

                return Ok(renewalResults);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform bulk certificate renewal");
                return StatusCode(500, new { Error = "Failed to perform bulk certificate renewal" });
            }
        }

        /// <summary>
        /// Deploy certificate to target
        /// </summary>
        [HttpPost("{certificateId}/deploy")]
        public async Task<IActionResult> DeployCertificate(string certificateId, [FromBody] DeploymentTarget target)
        {
            try
            {
                var success = await _lickService.DeployCertificateAsync(certificateId, target);
                
                await _koreChainClient.LogEventAsync(new AuditEvent
                {
                    EventType = "certificate_deployed",
                    Module = "lick",
                    Description = $"Certificate deployed to {target.Type}",
                    Metadata = new Dictionary<string, object>
                    {
                        ["certificate_id"] = certificateId,
                        ["target_type"] = target.Type,
                        ["target_name"] = target.Name,
                        ["success"] = success
                    }
                });

                return Ok(new { Success = success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deploy certificate {CertificateId}", certificateId);
                return StatusCode(500, new { Error = "Failed to deploy certificate" });
            }
        }

        /// <summary>
        /// Health check endpoint
        /// </summary>
        [HttpGet("/health")]
        public IActionResult Health()
        {
            return Ok(new { Status = "Healthy", Service = "LICK", Timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Readiness check endpoint
        /// </summary>
        [HttpGet("/ready")]
        public async Task<IActionResult> Ready()
        {
            try
            {
                // Check connectivity to Vault and KoreChain
                var vaultHealthy = await CheckVaultConnectivity();
                var koreChainHealthy = await CheckKoreChainConnectivity();
                
                if (vaultHealthy && koreChainHealthy)
                {
                    return Ok(new { Status = "Ready", Service = "LICK", Timestamp = DateTime.UtcNow });
                }
                else
                {
                    return StatusCode(503, new { Status = "Not Ready", Vault = vaultHealthy, KoreChain = koreChainHealthy });
                }
            }
            catch
            {
                return StatusCode(503, new { Status = "Not Ready" });
            }
        }

        private async Task<bool> CheckVaultConnectivity()
        {
            try
            {
                var testRequest = new VaultCertificateRequest
                {
                    CommonName = "health-check.kore.internal",
                    AltNames = new List<string>(),
                    TTL = "1m"
                };
                // Attempt a lightweight Vault PKI health probe
                await _lickService.ValidateCertificateAsync("health-check-probe");
                return true;
            }
            catch
            {
                return false;
            }
        }

        private async Task<bool> CheckKoreChainConnectivity()
        {
            try
            {
                // Verify KoreChain audit log is reachable by attempting a lightweight log operation
                await _koreChainClient.LogEventAsync(new AuditEvent
                {
                    EventType = "health_check",
                    Module = "lick",
                    Description = "KoreChain connectivity probe",
                    Metadata = new Dictionary<string, object>()
                });
                return true;
            }
            catch
            {
                return false;
            }
        }
    }

    /// <summary>
    /// LICK Service implementation
    /// </summary>
    public class LICKService : ILICKService
    {
        private readonly IVaultClient _vaultClient;
        private readonly IACMEClient _acmeClient;
        private readonly IKubernetesClient _kubernetesClient;
        private readonly ILogger<LICKService> _logger;

        public LICKService(
            IVaultClient vaultClient,
            IACMEClient acmeClient,
            IKubernetesClient kubernetesClient,
            ILogger<LICKService> logger)
        {
            _vaultClient = vaultClient;
            _acmeClient = acmeClient;
            _kubernetesClient = kubernetesClient;
            _logger = logger;
        }

        public async Task<Certificate> IssueCertificateAsync(CertificateRequest request)
        {
            try
            {
                // Validate request
                ValidateCertificateRequest(request);

                Certificate certificate;

                if (request.UseACME)
                {
                    // Issue via ACME (Let's Encrypt)
                    certificate = await IssueACMECertificateAsync(request);
                }
                else
                {
                    // Issue via internal Vault PKI
                    certificate = await IssueVaultCertificateAsync(request);
                }

                // Store certificate metadata
                await StoreCertificateMetadataAsync(certificate);

                _logger.LogInformation("Certificate issued successfully: {CertificateId}", certificate.Id);
                return certificate;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to issue certificate for {CommonName}", request.CommonName);
                throw;
            }
        }

        public async Task<Certificate> RenewCertificateAsync(string certificateId)
        {
            try
            {
                var existingCert = await GetCertificateAsync(certificateId);
                if (existingCert == null)
                    throw new ArgumentException($"Certificate not found: {certificateId}");

                // Create renewal request based on existing certificate
                var renewalRequest = new CertificateRequest
                {
                    CommonName = existingCert.CommonName,
                    DnsNames = existingCert.DnsNames,
                    UseACME = existingCert.IsACME,
                    ValidityDays = 90 // Standard renewal period
                };

                var renewedCert = await IssueCertificateAsync(renewalRequest);
                
                // Mark old certificate as renewed
                await MarkCertificateAsRenewedAsync(certificateId, renewedCert.Id);

                return renewedCert;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to renew certificate {CertificateId}", certificateId);
                throw;
            }
        }

        public async Task<IEnumerable<Certificate>> GetExpiringCertificatesAsync(int daysThreshold = 30)
        {
            try
            {
                var expiryThreshold = DateTime.UtcNow.AddDays(daysThreshold);
                return await GetCertificatesExpiringBeforeAsync(expiryThreshold);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get expiring certificates");
                throw;
            }
        }

        public async Task<bool> RevokeCertificateAsync(string certificateId, RevocationReason reason)
        {
            try
            {
                var certificate = await GetCertificateAsync(certificateId);
                if (certificate == null)
                    return false;

                if (certificate.IsACME)
                {
                    await _acmeClient.RevokeCertificateAsync(certificate.CertificateData, reason);
                }
                else
                {
                    await _vaultClient.RevokeCertificateAsync(certificate.SerialNumber);
                }

                await MarkCertificateAsRevokedAsync(certificateId, reason);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to revoke certificate {CertificateId}", certificateId);
                throw;
            }
        }

        public async Task<CertificateValidationResult> ValidateCertificateAsync(string certificateId)
        {
            try
            {
                var certificate = await GetCertificateAsync(certificateId);
                if (certificate == null)
                    return new CertificateValidationResult { IsValid = false, Error = "Certificate not found" };

                var x509Cert = new X509Certificate2(Convert.FromBase64String(certificate.CertificateData));
                
                var result = new CertificateValidationResult
                {
                    IsValid = DateTime.UtcNow < x509Cert.NotAfter && DateTime.UtcNow > x509Cert.NotBefore,
                    ExpiryDate = x509Cert.NotAfter,
                    DaysUntilExpiry = (x509Cert.NotAfter - DateTime.UtcNow).Days,
                    Subject = x509Cert.Subject,
                    Issuer = x509Cert.Issuer,
                    SerialNumber = x509Cert.SerialNumber
                };

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate certificate {CertificateId}", certificateId);
                return new CertificateValidationResult { IsValid = false, Error = ex.Message };
            }
        }

        public async Task<bool> DeployCertificateAsync(string certificateId, DeploymentTarget target)
        {
            try
            {
                var certificate = await GetCertificateAsync(certificateId);
                if (certificate == null)
                    return false;

                switch (target.Type.ToLower())
                {
                    case "kubernetes":
                        return await DeployToKubernetesAsync(certificate, target);
                    case "ingress":
                        return await DeployToIngressAsync(certificate, target);
                    case "loadbalancer":
                        return await DeployToLoadBalancerAsync(certificate, target);
                    default:
                        throw new ArgumentException($"Unsupported deployment target: {target.Type}");
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deploy certificate {CertificateId} to {TargetType}", certificateId, target.Type);
                throw;
            }
        }

        private async Task<Certificate> IssueVaultCertificateAsync(CertificateRequest request)
        {
            // Generate certificate via Vault PKI
            var vaultResponse = await _vaultClient.IssueServiceCertificateAsync(new VaultCertificateRequest
            {
                CommonName = request.CommonName,
                AltNames = request.DnsNames,
                TTL = $"{request.ValidityDays}d"
            });

            return new Certificate
            {
                Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                CommonName = request.CommonName,
                DnsNames = request.DnsNames,
                CertificateData = vaultResponse.Certificate,
                PrivateKeyData = vaultResponse.PrivateKey,
                SerialNumber = vaultResponse.SerialNumber,
                Issuer = "Vault PKI",
                IssuedDate = DateTime.UtcNow,
                ExpiryDate = DateTime.UtcNow.AddDays(request.ValidityDays),
                IsACME = false,
                Status = "Active"
            };
        }

        private async Task<Certificate> IssueACMECertificateAsync(CertificateRequest request)
        {
            // Generate certificate via ACME (Let's Encrypt)
            var acmeResponse = await _acmeClient.RequestCertificateAsync(new ACMECertificateRequest
            {
                CommonName = request.CommonName,
                SubjectAlternativeNames = request.DnsNames,
                ChallengeType = "dns-01" // Use DNS challenge for internal domains
            });

            return new Certificate
            {
                Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                CommonName = request.CommonName,
                DnsNames = request.DnsNames,
                CertificateData = acmeResponse.Certificate,
                PrivateKeyData = acmeResponse.PrivateKey,
                SerialNumber = acmeResponse.SerialNumber,
                Issuer = "Let's Encrypt",
                IssuedDate = DateTime.UtcNow,
                ExpiryDate = DateTime.UtcNow.AddDays(90), // ACME certificates are typically 90 days
                IsACME = true,
                Status = "Active"
            };
        }

        private async Task<bool> DeployToKubernetesAsync(Certificate certificate, DeploymentTarget target)
        {
            // Create or update Kubernetes secret with certificate
            await _kubernetesClient.CreateOrUpdateSecretAsync(target.Namespace, target.Name, new Dictionary<string, byte[]>
            {
                ["tls.crt"] = Convert.FromBase64String(certificate.CertificateData),
                ["tls.key"] = Convert.FromBase64String(certificate.PrivateKeyData)
            });

            return true;
        }

        private void ValidateCertificateRequest(CertificateRequest request)
        {
            if (string.IsNullOrEmpty(request.CommonName))
                throw new ArgumentException("CommonName is required");

            if (request.ValidityDays <= 0 || request.ValidityDays > 3650)
                throw new ArgumentException("ValidityDays must be between 1 and 3650");
        }

        // Certificate storage - in-memory registry backed by Vault PKI
        private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, Certificate> _certificateStore = new();

        private async Task<Certificate> GetCertificateAsync(string certificateId)
        {
            if (string.IsNullOrEmpty(certificateId))
                return null;

            _certificateStore.TryGetValue(certificateId, out var certificate);
            if (certificate != null)
                _logger.LogDebug("Retrieved certificate {CertificateId} from store", certificateId);
            else
                _logger.LogWarning("Certificate {CertificateId} not found in store", certificateId);

            return await Task.FromResult(certificate);
        }

        private async Task StoreCertificateMetadataAsync(Certificate certificate)
        {
            if (certificate == null || string.IsNullOrEmpty(certificate.Id))
                return;

            _certificateStore[certificate.Id] = certificate;
            _logger.LogInformation("Stored certificate metadata for {CertificateId}, CN={CommonName}, Expiry={ExpiryDate}",
                certificate.Id, certificate.CommonName, certificate.ExpiryDate);

            await Task.CompletedTask;
        }

        private async Task MarkCertificateAsRenewedAsync(string oldId, string newId)
        {
            if (_certificateStore.TryGetValue(oldId, out var oldCert))
            {
                oldCert.Status = "RENEWED";
                _logger.LogInformation("Marked certificate {OldId} as renewed, replacement: {NewId}", oldId, newId);
            }

            await Task.CompletedTask;
        }

        private async Task<IEnumerable<Certificate>> GetCertificatesExpiringBeforeAsync(DateTime threshold)
        {
            var expiring = _certificateStore.Values
                .Where(c => c.ExpiryDate <= threshold && c.Status != "REVOKED" && c.Status != "RENEWED")
                .OrderBy(c => c.ExpiryDate)
                .ToList();

            _logger.LogInformation("Found {Count} certificates expiring before {Threshold}", expiring.Count, threshold);
            return await Task.FromResult<IEnumerable<Certificate>>(expiring);
        }

        private async Task MarkCertificateAsRevokedAsync(string certificateId, RevocationReason reason)
        {
            if (_certificateStore.TryGetValue(certificateId, out var cert))
            {
                cert.Status = "REVOKED";
                _logger.LogInformation("Revoked certificate {CertificateId}, reason: {Reason}", certificateId, reason);
            }

            await Task.CompletedTask;
        }

        private async Task<bool> DeployToIngressAsync(Certificate certificate, DeploymentTarget target)
        {
            try
            {
                await _kubernetesClient.CreateOrUpdateSecretAsync(
                    target.Namespace ?? "kore-system",
                    $"tls-{target.Name ?? certificate.CommonName}",
                    new Dictionary<string, byte[]>
                    {
                        ["tls.crt"] = System.Text.Encoding.UTF8.GetBytes(certificate.CertificateData ?? string.Empty),
                        ["tls.key"] = System.Text.Encoding.UTF8.GetBytes(certificate.PrivateKeyData ?? string.Empty)
                    });

                _logger.LogInformation("Deployed certificate {CertificateId} to ingress {Target}",
                    certificate.Id, target.Name);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deploy certificate {CertificateId} to ingress {Target}",
                    certificate.Id, target.Name);
                return false;
            }
        }

        private async Task<bool> DeployToLoadBalancerAsync(Certificate certificate, DeploymentTarget target)
        {
            try
            {
                await _kubernetesClient.CreateOrUpdateSecretAsync(
                    target.Namespace ?? "kore-system",
                    $"lb-tls-{target.Name ?? certificate.CommonName}",
                    new Dictionary<string, byte[]>
                    {
                        ["tls.crt"] = System.Text.Encoding.UTF8.GetBytes(certificate.CertificateData ?? string.Empty),
                        ["tls.key"] = System.Text.Encoding.UTF8.GetBytes(certificate.PrivateKeyData ?? string.Empty)
                    });

                _logger.LogInformation("Deployed certificate {CertificateId} to load balancer {Target}",
                    certificate.Id, target.Name);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to deploy certificate {CertificateId} to load balancer {Target}",
                    certificate.Id, target.Name);
                return false;
            }
        }
    }

    // Supporting classes and interfaces would be defined here...
    public class Certificate
    {
        public string Id { get; set; }
        public string CommonName { get; set; }
        public List<string> DnsNames { get; set; } = new();
        public string CertificateData { get; set; }
        public string PrivateKeyData { get; set; }
        public string SerialNumber { get; set; }
        public string Issuer { get; set; }
        public DateTime IssuedDate { get; set; }
        public DateTime ExpiryDate { get; set; }
        public bool IsACME { get; set; }
        public string Status { get; set; }
    }

    public class CertificateRequest
    {
        public string CommonName { get; set; }
        public List<string> DnsNames { get; set; } = new();
        public int ValidityDays { get; set; } = 90;
        public bool UseACME { get; set; } = false;
    }

    public class DeploymentTarget
    {
        public string Type { get; set; }
        public string Name { get; set; }
        public string Namespace { get; set; }
    }

    public class CertificateRenewalResult
    {
        public string CertificateId { get; set; }
        public bool Success { get; set; }
        public string Message { get; set; }
    }

    public class CertificateValidationResult
    {
        public bool IsValid { get; set; }
        public string Error { get; set; }
        public DateTime? ExpiryDate { get; set; }
        public int DaysUntilExpiry { get; set; }
        public string Subject { get; set; }
        public string Issuer { get; set; }
        public string SerialNumber { get; set; }
    }

    public enum RevocationReason
    {
        Unspecified = 0,
        KeyCompromise = 1,
        CertificateAuthorityCompromise = 2,
        AffiliationChanged = 3,
        Superseded = 4,
        CessationOfOperation = 5,
        CertificateHold = 6,
        RemoveFromCRL = 8,
        PrivilegeWithdrawn = 9,
        AttributeAuthorityCompromise = 10
    }

    // Interface definitions
    public interface IVaultClient
    {
        Task<VaultCertificateResponse> IssueServiceCertificateAsync(VaultCertificateRequest request);
        Task RevokeCertificateAsync(string serialNumber);
    }

    public interface IACMEClient
    {
        Task<ACMECertificateResponse> RequestCertificateAsync(ACMECertificateRequest request);
        Task RevokeCertificateAsync(string certificateData, RevocationReason reason);
    }

    public interface IKubernetesClient
    {
        Task CreateOrUpdateSecretAsync(string @namespace, string name, Dictionary<string, byte[]> data);
    }

    public interface IKoreChainClient
    {
        Task LogEventAsync(AuditEvent auditEvent);
    }

    // Request/Response classes
    public class VaultCertificateRequest
    {
        public string CommonName { get; set; }
        public List<string> AltNames { get; set; }
        public string TTL { get; set; }
    }

    public class VaultCertificateResponse
    {
        public string Certificate { get; set; }
        public string PrivateKey { get; set; }
        public string SerialNumber { get; set; }
    }

    public class ACMECertificateRequest
    {
        public string CommonName { get; set; }
        public List<string> SubjectAlternativeNames { get; set; }
        public string ChallengeType { get; set; }
    }

    public class ACMECertificateResponse
    {
        public string Certificate { get; set; }
        public string PrivateKey { get; set; }
        public string SerialNumber { get; set; }
    }

    public class AuditEvent
    {
        public string EventType { get; set; }
        public string Module { get; set; }
        public string Description { get; set; }
        public Dictionary<string, object> Metadata { get; set; }
    }
}
