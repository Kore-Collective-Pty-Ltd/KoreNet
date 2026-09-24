# KoreNet Banking Services - Production API Credentials
**Generated:** September 25, 2025 07:51 UTC  
**Environment:** Production  
**Key Vault:** koreconfigsa (Premium Tier)  

---

## 🏦 Client API Keys - Production Environment

### 📋 Client 1: Gustavo@korenet.vip
- **Client ID:** `gustavo-korenet-vip`
- **Email:** `Gustavo@korenet.vip`
- **API Key:** `kn_prod_389071204_508486552_gustavo`
- **Rate Limit:** 10,000 requests/minute (Burst: 50,000)
- **Permissions:** read, write, transfer, vault_access, performance_monitoring
- **Services:** KoreNet API, KoreVault Security, KoreNow Performance
- **Status:** ✅ Active
- **Key Vault Secret:** `api-key-gustavo-korenet-vip`

### 📋 Client 2: fidelity@korenet.vip  
- **Client ID:** `fidelity-korenet-vip`
- **Email:** `fidelity@korenet.vip`
- **API Key:** `kn_prod_695556607_721782332_fidelity`
- **Rate Limit:** 25,000 requests/minute (Burst: 100,000)
- **Permissions:** read, write, transfer, vault_access, performance_monitoring, institutional_access
- **Services:** KoreNet API, KoreVault Security, KoreNow Performance
- **Status:** ✅ Active  
- **Key Vault Secret:** `api-key-fidelity-korenet-vip`

---

## 🔐 Security Features

✅ **Premium Azure Key Vault Storage**  
✅ **HTTPS-Only Enforcement**  
✅ **Request Logging & Monitoring**  
✅ **Suspicious Activity Alerts**  
✅ **90-Day Key Rotation Policy**  
✅ **High-Performance Rate Limits**  

---

## 🌐 Service Endpoints

- **KoreNet API:** `https://korenet-api.bank.korenet.cloud`
- **KoreVault Security:** `https://korevault-security.bank.korenet.cloud` 
- **KoreNow Performance:** `https://korenow-performance.bank.korenet.cloud`

---

## 📊 Usage Instructions

### Authentication Header
```
Authorization: Bearer {API_KEY}
```

### Example API Call
```bash
curl -H "Authorization: Bearer kn_prod_389071204_508486552_gustavo" \
     -H "Content-Type: application/json" \
     https://korenet-api.bank.korenet.cloud/api/v1/account/balance
```

### Rate Limit Headers
- `X-RateLimit-Limit`: Maximum requests per minute
- `X-RateLimit-Remaining`: Remaining requests in current window
- `X-RateLimit-Reset`: Time when rate limit resets

---

## 🛡️ Security Guidelines

1. **Store API keys securely** - Never expose in client-side code
2. **Use HTTPS only** - All API calls must use encrypted connections  
3. **Monitor usage** - Track API calls and watch for unusual patterns
4. **Rotate keys** - Keys automatically rotate every 90 days
5. **Report issues** - Contact support immediately for any security concerns

---

**🏛️ Regulatory Compliance:** SARB, FIC, FSCA, Treasury  
**📞 Support:** bryan@korenet.cloud  
**🔒 Security:** security@korenet.cloud