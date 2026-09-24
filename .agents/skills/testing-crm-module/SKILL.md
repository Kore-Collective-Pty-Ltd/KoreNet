# Testing CRM Module

## Overview
Test the KoreCRM module endpoints locally using a standalone FastAPI server.

## Devin Secrets Needed
- None required for local in-memory testing
- `KORE_LICK_HMAC_KEY` — Optional, for production-grade LICK signature validation

## Prerequisites
- Repository cloned at `/home/ubuntu/repos/KoreNet`
- Python venv activated: `cd ~/repos/KoreNet && source .venv/bin/activate`
- `asyncpg` may need to be installed: `pip install asyncpg`

## Starting the CRM Server

The main `app.py` might fail to start due to unrelated issues (e.g., `add_api_route()` kwargs errors from other routers). If so, use a standalone CRM-only server:

```bash
cd ~/repos/KoreNet && source .venv/bin/activate
python3 -c "
from fastapi import FastAPI
from api.fastapi.crm_endpoints import router
app = FastAPI(title='CRM Test')
app.include_router(router)
import uvicorn
uvicorn.run(app, host='0.0.0.0', port=8002)
"
```

If the main app starts successfully, CRM endpoints are at `http://localhost:8000/api/v1/crm/`.
If using standalone, endpoints are at `http://localhost:8002/api/v1/crm/`.

## CRM Endpoint Testing Order

Test in this order due to data dependencies:

1. **Dashboard** (baseline): `GET /api/v1/crm/dashboard` — expect all zeros initially
2. **Create Contact**: `POST /api/v1/crm/contacts` — requires at least `first_name`+`last_name` or `organization_name`
3. **Update Contact**: `PUT /api/v1/crm/contacts/{id}` — test partial name updates for multi-word name preservation
4. **Create with Beneficiary**: `POST /api/v1/crm/contacts-with-beneficiary` — atomic contact+beneficiary creation
5. **Link/Unlink Beneficiary**: `POST/DELETE /api/v1/crm/contacts/{id}/beneficiaries/{ben_id}`
6. **Interactions**: `POST /api/v1/crm/contacts/{id}/interactions` — types: CALL, EMAIL, MEETING, PAYMENT
7. **Notes**: `POST /api/v1/crm/contacts/{id}/notes` — supports pinned notes
8. **Relationships**: `POST /api/v1/crm/contacts/{id}/relationships` — requires two contacts
9. **KYC Update**: `PUT /api/v1/crm/contacts/{id}/kyc` — statuses: NOT_STARTED, IN_PROGRESS, VERIFIED, FAILED, EXPIRED
10. **Sanctions Screening**: `POST /api/v1/crm/contacts/{id}/sanctions-screening` — country-based risk scoring
11. **Payments**: `POST /api/v1/crm/contacts/{id}/payments` — requires `amount_zar` > 0
12. **Settlements**: `POST /api/v1/crm/contacts/{id}/settlements`
13. **360° View**: `GET /api/v1/crm/contacts/{id}/360` — aggregates all contact data
14. **Hard Delete**: `DELETE /api/v1/crm/contacts/{id}/permanent` — verify orphan cleanup
15. **Audit Trail**: `GET /api/v1/crm/audit` — all mutations are audit-logged

## Key Validations

- **ID prefixes**: Contacts=`CRM-`, Interactions=`INT-`, Notes=`NOTE-`, Relationships=`REL-`, Beneficiaries=`BEN-`, Links=`BLINK-`
- **LICK signatures**: Every mutation response includes `lick_signature` (64 hex chars with HMAC key, empty string without)
- **Hard delete cleanup**: After permanent delete, dashboard counters must decrease for beneficiary_links, relationships, interactions, and notes
- **Sanctions screening**: ZA → CLEAR (risk_score=0), IR/KP/SY/CU → ELEVATED_RISK (risk_score=75+)
- **Multi-word names**: Updating `last_name` alone must preserve `first_name` in `full_name`
- **Error handling**: 404 for nonexistent contacts, 400 for missing required fields

## Common Issues
- Main app.py may crash on startup due to unrelated router issues — use standalone server workaround above
- In-memory backend means all data is lost on server restart
- No authentication required for CRM endpoints in local testing mode
- `asyncpg` must be installed even for in-memory mode (imported at module level)
