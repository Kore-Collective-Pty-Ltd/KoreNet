# KoreNet mTLS Client Certificates

## Bryan Maiden - Super Admin Certificate

**Subject:** bryan@korenet.cloud  
**Organization:** Kore Collective Pty Ltd  
**Organizational Unit:** KoreNet Super Admin  
**Access Level:** SUPER_ADMIN_ELEVATED  
**Validity:** 10 years (3650 days)

### Certificate Files

- **bryan-korenet-superadmin.crt** - X.509 certificate (public key)
- **bryan-korenet-superadmin.key** - Private key (4096-bit RSA)
- **bryan-korenet-superadmin.pfx** - PKCS#12 bundle (certificate + private key)
- **bryan-korenet-superadmin.pem** - PEM bundle (certificate + private key)
- **bryan-korenet-superadmin-metadata.json** - Certificate metadata and capabilities

### PFX Password

```
KoreNet2024SuperAdmin!
```

### Roles & Permissions

**Super Admin Roles:**
- superadmin
- korevault.read, korevault.write
- transfers.read, transfers.write
- escrow.read, escrow.write
- settlement.read, settlement.write
- blockchain.read, blockchain.write
- oracle.read, oracle.write
- router.read, router.write
- lick.admin, lick.sign, lick.verify
- orchestrator.admin
- persona.execute
- bridge.admin
- quantum.admin
- fabric.admin
- mesh.admin

### LICK Capabilities

- ✅ HMAC Signing
- ✅ Universal LICK
- ✅ Cross-Chain Authentication
- ✅ Military-Grade Validation
- ✅ Quantum Security

### Component Access

Full access to all KoreNet components:
- KoreOrchestrator
- KoreBridge
- KoreVault
- KoreLedger
- KoreRouter
- KoreOracle
- KoreNation
- KoreHQ
- UniversalLICK
- QuantumBridge
- BarclaysSupernode
- All Personas
- All Modules

### Azure Key Vault Storage

**Vault:** koreconfigsa  
**Secrets:**
- `bryan-korenet-superadmin-pfx` - Base64-encoded PFX bundle
- `bryan-korenet-superadmin-metadata` - Certificate metadata JSON

### Kubernetes Secret

**Namespace:** korenet  
**Secret Name:** bryan-korenet-superadmin-cert  
**Contents:**
- tls.crt (certificate)
- tls.key (private key)
- ca.crt (CA certificate)
- pfx-password (PFX password)

### Usage Examples

#### cURL with Client Certificate

```bash
curl https://api.korenet.cloud/health \
  --cert bryan-korenet-superadmin.crt \
  --key bryan-korenet-superadmin.key \
  --cacert bryan-korenet-superadmin.crt
```

#### Python with Client Certificate

```python
import requests

response = requests.get(
    'https://api.korenet.cloud/health',
    cert=('bryan-korenet-superadmin.crt', 'bryan-korenet-superadmin.key'),
    verify='bryan-korenet-superadmin.crt'
)
```

#### .NET with Client Certificate

```csharp
var handler = new HttpClientHandler();
var cert = new X509Certificate2("bryan-korenet-superadmin.pfx", "KoreNet2024SuperAdmin!");
handler.ClientCertificates.Add(cert);

var client = new HttpClient(handler);
var response = await client.GetAsync("https://api.korenet.cloud/health");
```

### Security Notes

- Private key is 4096-bit RSA for maximum security
- Certificate valid for 10 years (expires 2035-10-18)
- Supports both client and server authentication
- Wildcard SAN for *.korenet.cloud and *.korenet.vip
- Certificate stored securely in Azure Key Vault
- Kubernetes secret created in korenet namespace

### Certificate Verification

```bash
# View certificate details
openssl x509 -in bryan-korenet-superadmin.crt -noout -text

# Verify certificate and key match
openssl x509 -noout -modulus -in bryan-korenet-superadmin.crt | openssl md5
openssl rsa -noout -modulus -in bryan-korenet-superadmin.key | openssl md5

# Verify PFX bundle
openssl pkcs12 -info -in bryan-korenet-superadmin.pfx -passin pass:KoreNet2024SuperAdmin!
```

### Generated

**Date:** 2025-10-18T21:59:31Z  
**By:** Devin AI  
**For:** Bryan Maiden (bryan@korenet.cloud)
