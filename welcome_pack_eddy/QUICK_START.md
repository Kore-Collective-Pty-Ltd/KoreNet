# KoreNet Quick Start Guide
## For Developer: eddy@korenet.vip

---

## 🚀 Getting Started in 5 Minutes

### Step 1: Set Up Environment Variables

```bash
export EDDY_EMAIL="eddy@korenet.vip"
export EDDY_PASSWORD="<redacted:rotate>"
export EDDY_CERT_PASSWORD="<redacted:rotate>"
export EDDY_JWT_TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3OTQwMjQ2MTYsImlhdCI6MTc2MjQ4ODYxNiwic3ViIjoiZWRkeUBrb3JlbmV0LnZpcCIsIm5hbWUiOiJFZGR5IERldmVsb3BlciIsInVzZXJuYW1lIjoiZWRkeUBrb3JlbmV0LnZpcCIsImVtYWlsIjoiZWRkeUBrb3JlbmV0LnZpcCIsInJvbGUiOiJkZXZlbG9wZXIiLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQucmVhZCxrb3JldmF1bHQud3JpdGUscGRmLnZpZXcsZGV2ZWxvcGVyLmFjY2VzcyxyYWlscy5hY2Nlc3MiLCJwZXJtaXNzaW9ucyI6InZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHRyYW5zZmVyOmV4ZWN1dGUsdHJhbnNmZXI6cmVhZCxibG9ja2NoYWluOmFjY2VzcyxkZXZlbG9wZXI6YWNjZXNzLHJhaWxzOmZ1bGxfYWNjZXNzLGFwaTpyZWFkLGFwaTp3cml0ZSIsInZhdWx0X2FjY2VzcyI6WyJyZWFkIiwid3JpdGUiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsInBhc3N3b3JkX2hhc2giOiIzMGU4ZjUzZTk2MzU1ZDMyOTI3NDZjODQ4ZTc0NTExNGJmOTgyZDQzNzA4Yjk4NTFhODBhODg4OGI1YjFmYjkyIiwiYXV0aF9tZXRob2QiOiJjbGllbnRfY2VydF9vcl9qd3QiLCJjbGllbnRfY2VydF9jbiI6ImVkZHlAa29yZW5ldC52aXAifQ.KVqiqOcRY3cluLUyncVWnzaaoBgVpiJdt3PNLzk_LXo"
```

### Step 2: Test API Connection

```bash
curl -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     https://api.korenet.cloud/api/health
```

Expected response:
```json
{
  "status": "healthy",
  "timestamp": "2025-11-07T04:12:00Z"
}
```

### Step 3: Test with Client Certificate

```bash
curl --cert certificates/eddy-korenet-client.pem \
     --key certificates/eddy-korenet-client.key \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     https://api.korenet.cloud/api/health
```

---

## 📋 Common API Operations

### Get Vault Balance

```bash
curl -X GET \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     https://api.korenet.cloud/api/vault/balance
```

### List Vaults

```bash
curl -X GET \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     https://api.korenet.cloud/api/vault/list
```

### Create Vault

```bash
curl -X POST \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "name": "My Development Vault",
       "currency": "USD",
       "owner": "eddy@korenet.vip"
     }' \
     https://api.korenet.cloud/api/vault/create
```

### Execute Transfer

```bash
curl -X POST \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "fromVaultId": "vault-source-id",
       "toVaultId": "vault-destination-id",
       "amount": 100.00,
       "currency": "USD",
       "signers": ["eddy@korenet.vip"],
       "description": "Test transfer"
     }' \
     https://api.korenet.cloud/api/transfer/vault-to-vault
```

### Get Transaction History

```bash
curl -X GET \
     -H "Authorization: Bearer $EDDY_JWT_TOKEN" \
     -H "Content-Type: application/json" \
     https://api.korenet.cloud/api/transactions/history
```

---

## 🐍 Python Example

```python
import requests
import os

# Set up authentication
EDDY_JWT_TOKEN = os.getenv('EDDY_JWT_TOKEN')
BASE_URL = 'https://api.korenet.cloud'

headers = {
    'Authorization': f'Bearer {EDDY_JWT_TOKEN}',
    'Content-Type': 'application/json'
}

# Test API health
response = requests.get(f'{BASE_URL}/api/health', headers=headers)
print(f'Health Check: {response.json()}')

# Get vault balance
response = requests.get(f'{BASE_URL}/api/vault/balance', headers=headers)
print(f'Vault Balance: {response.json()}')

# Execute transfer
transfer_data = {
    'fromVaultId': 'vault-123',
    'toVaultId': 'vault-456',
    'amount': 100.00,
    'currency': 'USD',
    'signers': ['eddy@korenet.vip'],
    'description': 'Python API test'
}

response = requests.post(
    f'{BASE_URL}/api/transfer/vault-to-vault',
    headers=headers,
    json=transfer_data
)
print(f'Transfer Result: {response.json()}')
```

---

## 💎 Ruby/Rails Example

```ruby
require 'net/http'
require 'json'
require 'openssl'

# Set up authentication
EDDY_JWT_TOKEN = ENV['EDDY_JWT_TOKEN']
BASE_URL = 'https://api.korenet.cloud'

# Helper method for API requests
def korenet_request(endpoint, method: :get, body: nil, use_cert: false)
  uri = URI("#{BASE_URL}#{endpoint}")
  http = Net::HTTP.new(uri.host, uri.port)
  http.use_ssl = true
  
  if use_cert
    http.cert = OpenSSL::X509::Certificate.new(File.read('certificates/eddy-korenet-client.crt'))
    http.key = OpenSSL::PKey::RSA.new(File.read('certificates/eddy-korenet-client.key'))
  end
  
  request = case method
  when :get
    Net::HTTP::Get.new(uri.request_uri)
  when :post
    Net::HTTP::Post.new(uri.request_uri)
  end
  
  request['Authorization'] = "Bearer #{EDDY_JWT_TOKEN}"
  request['Content-Type'] = 'application/json'
  request.body = body.to_json if body
  
  response = http.request(request)
  JSON.parse(response.body)
end

# Test API health
puts korenet_request('/api/health')

# Get vault balance
puts korenet_request('/api/vault/balance')

# Execute transfer
transfer_data = {
  fromVaultId: 'vault-123',
  toVaultId: 'vault-456',
  amount: 100.00,
  currency: 'USD',
  signers: ['eddy@korenet.vip'],
  description: 'Ruby API test'
}

puts korenet_request('/api/transfer/vault-to-vault', method: :post, body: transfer_data, use_cert: true)
```

---

## 🔧 Troubleshooting

### Issue: 401 Unauthorized

**Solution:** Check that your JWT token is correctly set and not expired.

```bash
# Verify token is set
echo $EDDY_JWT_TOKEN

# If empty, set it again
export EDDY_JWT_TOKEN="your-token-here"
```

### Issue: SSL Certificate Error

**Solution:** Ensure certificate files have correct permissions.

```bash
chmod 600 certificates/eddy-korenet-client.key
chmod 644 certificates/eddy-korenet-client.crt
```

### Issue: Connection Timeout

**Solution:** Check network connectivity and firewall rules.

```bash
# Test DNS resolution
nslookup api.korenet.cloud

# Test connectivity
ping api.korenet.cloud

# Test HTTPS connectivity
curl -I https://api.korenet.cloud
```

### Issue: Invalid Signature

**Solution:** Regenerate JWT token using the provided script.

```bash
cd tools
export EDDY_PASSWORD="<redacted:rotate>"
python3 generate_jwt_token_eddy.py
```

---

## 📚 Next Steps

1. **Explore API Documentation:** Review the OpenAPI/Swagger files in `openapi_docs/`
2. **Set Up Development Environment:** Configure your IDE with certificates and environment variables
3. **Build Your First Integration:** Start with simple vault operations
4. **Join Developer Community:** Connect with other developers at dev-community@korenet.cloud
5. **Read Best Practices:** Review security and performance guidelines in the main README

---

## 🆘 Getting Help

- **Documentation:** https://docs.korenet.cloud
- **API Reference:** https://api.korenet.cloud/swagger
- **Support Email:** dev-support@korenet.cloud
- **Emergency:** emergency@korenet.cloud

---

**Happy Coding! 🚀**

*Kore Collective (Pty) Ltd - Registration Number: 2020/118214/07*
