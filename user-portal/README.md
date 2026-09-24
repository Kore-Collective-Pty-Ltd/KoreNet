# KoreNet Welcome Pack User Portal

## Overview

The KoreNet Welcome Pack User Portal is a comprehensive web application that provides authenticated access to integration packages for South African banks and SARB regulatory compliance.

## Features

- **Role-Based Access Control**: Regular users can only view their own bank's welcome packs, while superadmin users have access to all packs
- **Secure Authentication**: JWT-based authentication with bcrypt password hashing
- **Microsoft 365 Authentication**: Entra ID sign-in support for enterprise access
- **Download Management**: Secure download of welcome pack ZIP files
- **Admin Panel**: Superadmin users can manage users and view system statistics
- **Dragon Crown Portal**: Submit and track approved USDT withdrawal requests (submission/tracking only; no direct settlement execution)
- **Responsive Design**: Material-UI based responsive interface

## Architecture

### Frontend
- React 18.2.0
- Material-UI 5.14.20
- React Router 6.20.0
- JWT authentication
- Axios for API calls

### Backend
- Node.js/Express
- JWT authentication
- Bcrypt password hashing
- Archiver for ZIP file generation
- CORS enabled

## Installation

### Prerequisites

- Node.js 18.x or higher
- npm or yarn

### Frontend Setup

```bash
cd frontend
npm install
npm start
```

The frontend will run on http://localhost:3000

### Backend Setup

```bash
cd backend
npm install
npm start
```

The backend API will run on http://localhost:3001

## Environment Variables

### Frontend

Create a `.env` file in the `frontend` directory:

```
REACT_APP_API_URL=https://api.korenet.cloud
```

### Backend

Create a `.env` file in the `backend` directory:

```
PORT=3001
JWT_SECRET=your-secure-random-jwt-secret-here-min-32-chars
NODE_ENV=production
FRONTEND_ORIGIN=http://localhost:3000
M365_TENANT_ID=common
M365_CLIENT_ID=your-entra-app-client-id
M365_ALLOWED_DOMAIN=korenet.cloud
M365_SUPERADMINS=admin@korenet.cloud,ops@korenet.cloud
ALLOW_DEMO_USERS=true
ADMIN_PASSWORD_HASH=$2a$12$...
CAPITEC_PASSWORD_HASH=$2a$12$...
```

**Required Environment Variables:**
- `JWT_SECRET` - **REQUIRED**. Secure random string for JWT signing (minimum 32 characters recommended)
- `FRONTEND_ORIGIN` - Frontend URL for CORS (default: http://localhost:3000)
- `M365_CLIENT_ID` - Entra app client ID used to validate M365 login
- `M365_TENANT_ID` - Entra tenant ID (default: common)
- `M365_ALLOWED_DOMAIN` - Optional domain restriction for M365 logins
- `M365_SUPERADMINS` - Comma-separated emails to elevate as superadmin
- `ALLOW_DEMO_USERS` - Set to `true` to enable demo users for development (default: false)
- `ADMIN_PASSWORD_HASH` - **REQUIRED** when ALLOW_DEMO_USERS=true. Bcrypt hash for admin user
- `CAPITEC_PASSWORD_HASH` - **REQUIRED** when ALLOW_DEMO_USERS=true. Bcrypt hash for Capitec user

**Generating Password Hashes:**
```bash
# Generate a bcrypt hash for your password
node -e "console.log(require('bcryptjs').hashSync('admin123', 12))"
```

**Security Notes:** 
- The server will refuse to start without JWT_SECRET set
- Demo users are disabled by default for security
- When demo users are enabled, password hashes must be provided via environment variables (no hardcoded defaults)

## Default Users

**Note:** Demo users are only available when `ALLOW_DEMO_USERS=true` is set in the environment.

### Superadmin (Demo)
- Email: admin@korenet.cloud
- Password: Set via ADMIN_PASSWORD_HASH environment variable
- Access: All welcome packs and admin panel

### Bank User - Capitec (Demo)
- Email: capitec@korenet.cloud
- Password: Set via CAPITEC_PASSWORD_HASH environment variable
- Access: Capitec and SARB welcome packs only

**Example setup for demo users:**
```bash
# Generate password hashes
ADMIN_HASH=$(node -e "console.log(require('bcryptjs').hashSync('admin123', 12))")
CAPITEC_HASH=$(node -e "console.log(require('bcryptjs').hashSync('capitec123', 12))")

# Start server with demo users
JWT_SECRET=test-secret-min-32-chars \
ALLOW_DEMO_USERS=true \
ADMIN_PASSWORD_HASH="$ADMIN_HASH" \
CAPITEC_PASSWORD_HASH="$CAPITEC_HASH" \
npm start
```

For production use, disable demo users and implement proper user management with a database.

## API Endpoints

### Authentication

- `POST /api/auth/login` - User login
- `POST /api/auth/m365` - Microsoft 365 login (idToken exchange)
- `GET /api/auth/profile` - Get user profile (authenticated)

### Welcome Packs

- `GET /api/welcome-packs/:packId/download` - Download welcome pack ZIP (authenticated)

### Admin (Superadmin only)

- `GET /api/admin/users` - Get all users
- `GET /api/admin/stats` - Get system statistics

### Dragon Crown (Authenticated)

- `POST /api/dragon-crown/withdrawals` - Submit USDT withdrawal request
- `GET /api/dragon-crown/withdrawals/mine` - List own requests (superadmin sees all)

### Health Check

- `GET /health` - API health check

## Role-Based Access

### Regular Users
- Can view and download their own bank's welcome pack
- Can view and download SARB regulatory pack
- Cannot access other banks' packs
- Cannot access admin panel

### Superadmin Users
- Can view and download all welcome packs
- Can access admin panel
- Can view all users
- Can view system statistics

## Available Welcome Packs

1. **SARB** - South African Reserve Bank regulatory integration
2. **Capitec Bank** - Vault pairing and card issuance
3. **Standard Bank** - Payment rails and settlement
4. **First National Bank** - Real-time payments integration
5. **Nedbank** - Corporate banking integration
6. **Absa Bank** - Multi-currency settlement
7. **Investec Bank** - Treasury and nostro accounts

## Security Features

- JWT token-based authentication
- Bcrypt password hashing
- Role-based access control
- Secure file download with access validation
- CORS protection
- Token expiration (24 hours)

## Production Deployment

### Frontend

```bash
cd frontend
npm run build
```

Deploy the `build` directory to your web server or CDN.

### Backend

```bash
cd backend
npm start
```

Deploy to your Node.js hosting platform (Azure App Service, AWS, etc.).

## Run on AKS (`dc.korenet.cloud`)

Deployment assets are provided under `user-portal/aks/` and include:

- Namespace, ConfigMap, Deployment, Service, and Ingress manifests
- `secret.example.yaml` for required sensitive values
- `deploy-aks.ps1` to build, push, patch image tags, and apply manifests

### AKS quick-start

1. Copy `user-portal/aks/secret.example.yaml` to `user-portal/aks/secret.yaml` and set values.
2. Ensure DNS for `dc.korenet.cloud` points to your ingress controller public IP.
3. Ensure TLS secret `dc-korenet-cloud-tls` exists in namespace `dragon-crown`.
4. Run deploy script:
	- `./user-portal/deploy-aks.ps1 -AcrName <yourAcrName> -ImageTag v1 -M365ClientId <entraClientId> -M365TenantId <tenantOrCommon>`

### Security guardrail

Dragon Crown endpoints only submit and track requests. They do **not** execute live payment/settlement operations.

## Docker Deployment

### Frontend Dockerfile

```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build
EXPOSE 3000
CMD ["npx", "serve", "-s", "build", "-l", "3000"]
```

### Backend Dockerfile

```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install --production
COPY . .
EXPOSE 3001
CMD ["node", "server.js"]
```

## Support

For technical support:
- Email: support@korenet.cloud
- Documentation: https://docs.korenet.cloud

## Version

- v7.7.7 - Current production version
- Released: November 2025
- Maintained by: Kore Collective Pty Ltd

## License

Proprietary - Kore Collective Pty Ltd
All rights reserved.
