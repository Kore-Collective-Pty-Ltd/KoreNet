# JWT Superadmin Token Generator

## Overview
This script generates JWT superadmin tokens for KoreNet API production use, replacing the broken benjii dashboard API key creation functionality.

## Usage

### Generate New Token
```bash
# Generate token with 24 hour expiration (default)
python3 generate_superadmin_jwt_token.py

# Generate token with custom expiration
python3 generate_superadmin_jwt_token.py 48
```

### View Token Claims
```bash
python3 generate_superadmin_jwt_token.py --decode <token>
```

### Test Token Authentication
```bash
python3 generate_superadmin_jwt_token.py --test <token>
```

## Token Claims
The generated superadmin token includes:
- **Role**: `superadmin`
- **Permissions**: Full vault, transfer, blockchain, and admin access
- **Subject**: `bryan@korenet.cloud`
- **Issuer**: `korenet.cloud`
- **Audience**: `api.korenet.cloud`

## API Usage
```bash
# Use with curl
curl -H "Authorization: Bearer <token>" https://api.korenet.cloud/api/info

# Set as environment variable
export KORENET_PROD_TOKEN="<token>"
```

## Security Notes
- Tokens expire after specified hours (default 24)
- Store tokens securely and rotate regularly
- Use HTTPS for all API calls
- Monitor token usage in audit logs
