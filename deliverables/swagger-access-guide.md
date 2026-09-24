# KoreNet API Swagger Documentation Access Guide

## 🚀 API Documentation Status

✅ **Both API specifications are fully functional and documented:**
- **Complete KoreNet API v1**: All enterprise endpoints including DAO approval workflow, identity management, transfers, user onboarding, and vault management
- **Open Banking API v1**: Regional compliance (PSD2, CMA9, CDR), settlement message relay, account information services, payment initiation services

## 📋 Available Documentation Formats

### 1. OpenAPI JSON Specifications
- **Complete KoreNet API**: `KoreNet-API-v1-swagger.json`
- **Open Banking API**: `KoreNet-OpenBanking-API-v1-swagger.json`

### 2. Postman Collections
- **DAO Approval System**: `KoreNet-DAO-Approval-System.postman_collection.json`
- **Open Banking API**: `KoreNet-OpenBanking-API.postman_collection.json`

### 3. Test Scripts
- **Open Banking Workflow**: `test-open-banking-api.py`
- **Callable Vault Insurance**: `test-callable-vault-insurance.py`
- **Complete DAO Workflow**: `test-complete-dao-workflow.py`
- **User Onboarding**: `test-onboarding-system.py`

## 🔧 Local Access (Working)

**Swagger UI**: http://localhost/swagger
- Switch between API specifications using the dropdown
- All endpoints are fully documented with request/response schemas
- Interactive testing available with authentication

## ⚠️ Public URL Issue

The exposed public URLs contain authentication credentials that browsers reject:
- `https://user:c8cdc997ca027af0117ef0796804025f@fabric-code-review-app-tunnel-mjg8dkxy.devinapps.com`
- `https://user:a0f3ee536b138ec77ca623b385b35121@fabric-code-review-app-tunnel-fr3z97d5.devinapps.com`

**Error**: `ERR_INVALID_AUTH_CREDENTIALS` - browsers reject embedded authentication credentials in URLs.

## 🛠️ Technical Implementation Status

### ✅ Completed Components
1. **Open Banking API** with dynamic regional support
2. **Settlement message relay** system for external Open Banking environments
3. **Callable vault insurance** with automatic sovereign surety bond issuance
4. **User onboarding system** with @korenet.cloud/@korenet.vip domains
5. **DAO-style authorization workflow** for automated payment approvals
6. **Comprehensive Swagger documentation** for both APIs

### 🔧 Infrastructure Status
- ✅ .NET SDK 9.0.x installed and working
- ✅ KoreNet.API builds successfully (667 warnings, 0 errors)
- ✅ API server running on https://api.korenet.cloud/api
- ✅ Nginx reverse proxy configured and running
- ✅ Both OpenAPI specifications exported successfully

## 📊 API Endpoints Summary

### Open Banking API
- `POST /api/open-banking/account-information/accounts` - Account information services
- `POST /api/open-banking/payment-initiation/payments` - Payment initiation services
- `GET /api/open-banking/payment-initiation/payments/{paymentId}/status` - Payment status
- `POST /api/open-banking/webhooks/settlement` - Settlement webhooks
- `GET /api/open-banking/regions/{region}/compliance` - Regional compliance
- `POST /api/open-banking/consent/authorize` - Consent authorization

### DAO Approval Workflow
- `POST /api/Approval/initiate-payment` - Initiate payment approval
- `GET /api/Approval/requests/{requestId}` - Get approval request
- `GET /api/Approval/pending` - Get pending approvals
- `POST /api/Approval/vote` - Submit approval vote
- `GET /api/Approval/status/{requestId}` - Check approval status

### User Onboarding
- `POST /api/onboarding/create-user` - Create user with domain assignment
- `POST /api/onboarding/generate-signing-keys` - Generate cryptographic keys
- `POST /api/onboarding/create-callable-vault` - Create vault with insurance

## 🎯 Next Steps

1. **Import OpenAPI JSON** into your preferred API documentation tool
2. **Use Postman collections** for interactive testing
3. **Run test scripts** to validate functionality
4. **Access local Swagger UI** for complete documentation

The KoreNet Enterprise API with Open Banking is fully implemented and operational - only the public URL authentication issue prevents direct browser access to the Swagger documentation.
