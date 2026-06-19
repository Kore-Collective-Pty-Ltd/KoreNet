# Azure Logic Apps for KoreNet SWIFT Dispatch

This directory contains Azure Logic App workflow definitions for production SWIFT MT103 dispatch.

## Files

- `swift-treasury-dispatch-workflow.json` - Main Logic App workflow definition
- `deploy-logic-app.sh` - Deployment script for Azure

## Architecture

The Logic App receives payment dispatch requests from KoreNet Fabric via:
1. RabbitMQ (primary)
2. Redis (secondary)  
3. HTTP trigger (fallback)

It then:
1. Generates UETR and TRN
2. Builds MT103 message with proper SWIFT formatting
3. Sends to SWIFT provider API
4. Calls back to KoreNet with status/UETR

## Deployment

See `PRODUCTION_SWIFT_DEPLOYMENT_GUIDE.md` in the root directory for complete deployment instructions.
