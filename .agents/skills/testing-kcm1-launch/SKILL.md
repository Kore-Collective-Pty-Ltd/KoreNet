---
name: testing-kcm1-launch
description: Test KCM1 financial platform go-live flow end-to-end. Use when verifying KCM1_LAUNCH server, runbook execution, EventBus logging, and orchestrator sequencing.
---

# Testing KCM1 Launch Platform

## Overview
KCM1_LAUNCH is a standalone Node.js/Express platform inside KoreNet that boots the KCM1 financial system via sequential runbook execution with EventBus audit logging.

## Prerequisites
- Node.js (v16+)
- No external services or secrets required — runs fully locally

## Setup
```bash
cd KCM1_LAUNCH
npm install
node app/server.js
# Server starts on http://localhost:3000
```

## Key Endpoints
- `GET /go-live` — Triggers all 10 runbooks via the orchestrator and returns "KCM1 LIVE"
- All other routes return Express default 404

## What to Test

### Primary Flow: Go-Live
1. Start server (`node app/server.js`)
2. Hit `http://localhost:3000/go-live`
3. Verify browser shows "KCM1 LIVE"
4. Verify server console logs show all 10 runbook steps in order:
   - Infrastructure OK, Security ON, M1/M2/M3/M4 active, Locked + Settlement + FX Vaults active, Crypto engine live, Cards ready, Wise + banking rails active, M3/M4 liquidity active, KYC/AML ON, EventBus topics registered, Monitoring active
5. Verify 9 EventBus log lines (all except EVENTBUS_ENFORCEMENT which uses console.log directly)
6. Verify final message: "KCM1 IS NOW LIVE"

### Edge Cases
- **Invalid routes**: Hit `/` or `/invalid-route` — expect "Cannot GET /<path>" with HTTP 404, server should not crash
- **Idempotency**: Hit `/go-live` multiple times — each call should produce a full set of runbook logs with no errors

## Architecture Notes
- `app/eventbus.js` — Sets `global.sendToEventBus` for console-based EventBus logging to `korenet-infrastructure-events` topic
- `app/runbooks.js` — 10 named runbook functions; each calls `logEvent()` which logs to console and EventBus
- `app/orchestrator.js` — Iterates `Object.keys(runbooks)` sequentially; catches errors and routes to `korenet-infrastructure-errors`
- `app/server.js` — Requires eventbus first (sets global), then Express server with single `/go-live` route

## Common Issues
- If `sendToEventBus is not defined`, ensure `require("./eventbus")` is the first line in `server.js` (it sets a global)
- The server may need port 3000 free — check with `lsof -i :3000` if startup fails

## Devin Secrets Needed
None — KCM1_LAUNCH runs fully locally with no external dependencies.
