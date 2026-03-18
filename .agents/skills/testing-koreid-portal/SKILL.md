# Testing KoreID Transaction Portal

## Overview
The KoreID Transaction Portal is a FastAPI backend + React frontend app for looking up transactions by KoreID/UETR/TRN. It has two tiers: public (read-only) and SUPERADMIN (full management).

## Local Setup

### Backend
```bash
# Install dependencies (may need pip3 install if not in a venv)
pip3 install uvicorn fastapi python-multipart

# Start backend with SUPERADMIN token
KOREID_SUPERADMIN_TOKEN="<token>" python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The backend serves both the API and the frontend static files (from `app/static/`).

### Frontend
The frontend is pre-built and served from the backend's `app/static/` directory. If you need to rebuild:
```bash
cd koreid-portal/koreid-frontend
npm install && npm run build
cp -r dist/* ../koreid-backend/app/static/
```

### Directory Structure
- `koreid-portal/koreid-backend/app/main.py` — FastAPI backend
- `koreid-portal/koreid-backend/app/data/` — Transaction JSON data + PDF documents
- `koreid-portal/koreid-backend/app/static/` — Built frontend files
- `koreid-portal/koreid-frontend/src/App.tsx` — React frontend source

## Devin Secrets Needed
- `KOREID_SUPERADMIN_TOKEN` — SUPERADMIN authentication token (set as env var)

## Key Test Data
- **KoreID**: `18032602/01140001-840c-0a1b-03e8-00010dae09ff5`
- **UETR**: `af2c6bdf-a0ef-449c-92da-948a4479ff8a`
- **TRN**: `KOPS1-ACH-20260318-7BEF8A`
- **Amount**: USD 100,000,000.00

## API Endpoints for Testing

### Health Check
```bash
curl http://localhost:8000/healthz
```

### Transaction Lookup (Public)
```bash
curl -X POST http://localhost:8000/api/lookup \
  -H "Content-Type: application/json" \
  -d '{"koreId": "18032602/01140001-840c-0a1b-03e8-00010dae09ff5"}'
```

### SUPERADMIN Login
```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"token": "<SUPERADMIN_TOKEN>"}'
```

### Lookup with Admin Data
```bash
curl -X POST http://localhost:8000/api/lookup \
  -H "Content-Type: application/json" \
  -H "X-Admin-Token: <SUPERADMIN_TOKEN>" \
  -d '{"koreId": "18032602/01140001-840c-0a1b-03e8-00010dae09ff5"}'
```
Should include `admin` section with auditTrail and superadminActions.

### Execute Admin Action
```bash
curl -X POST http://localhost:8000/api/admin/action \
  -H "Content-Type: application/json" \
  -H "X-Admin-Token: <SUPERADMIN_TOKEN>" \
  -d '{"actionId": "SA-006", "koreId": "18032602/01140001-840c-0a1b-03e8-00010dae09ff5"}'
```

### Document Download
```bash
curl -o doc.pdf http://localhost:8000/api/documents/WF_Official_POP_ACH_20260318_080941.pdf
```

## Security Verification

### Path Traversal Protection
```bash
# Should return 403 "Access denied"
curl http://localhost:8000/..%2F..%2Fetc%2Fpasswd
curl http://localhost:8000/..%2Fdata%2Fexecution_results_kore_ops1_ach_media_law.json
```

### Empty Token Login (Default Disabled)
```bash
# Should return 401 when KOREID_SUPERADMIN_TOKEN env var is not set (default is empty string)
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"token": ""}'
```

## Browser Testing Notes
- The password input field in the SUPERADMIN login modal may be difficult to interact with via automated browser tools (computer use). Consider testing SUPERADMIN login via curl/API calls instead.
- The frontend at `http://localhost:8000` shows the portal landing page with search bar and SUPERADMIN Login button.
- Transaction lookup works by entering a KoreID, UETR, or TRN in the search bar.
- SUPERADMIN authentication uses `X-Admin-Token` header (not Authorization, to avoid tunnel proxy stripping).

## AKS Deployment
Deployment to `deals.korenet.cloud` requires:
- Azure Container Registry credentials (ACR_USERNAME, ACR_PASSWORD)
- Azure service principal (AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID)
- KOREID_SUPERADMIN_TOKEN as GitHub Actions secret
- DNS record for `deals.korenet.cloud` pointing to AKS ingress
- cert-manager + nginx ingress controller on the AKS cluster
