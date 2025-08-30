# Deployment Trigger for Version 4.5.2

This file triggers a new deployment to apply version 4.5.2 with all decimal/double type conversion fixes to production.

## Merged Fixes Status
- PR #456: ✅ Merged successfully - Fixed TransferHandler.cs line 1983
- PR #457: ✅ Merged successfully - Fixed VaultHandler.cs line 1228 and TransferHandler.cs line 183  
- PR #458: ✅ Merged successfully - Fixed TransferHandler.cs line 113
- PR #460: ✅ Merged successfully - Comprehensive decimal/double fixes with BalanceTypeConverter
- PR #462: ✅ Merged successfully - RabbitMQ configuration fixes
- PR #473: ✅ Merged successfully - Version update to 4.5.2

## Current Issue
All fixes are merged in main branch but production API still shows version 2.0.5 instead of 4.5.2.
GitHub Actions "KoreNet Build, Push & Deploy" workflow failed, preventing deployment.

## Solution
This commit triggers a new deployment workflow to deploy version 4.5.2 to production API.

## Target
- Production API: https://api.korenet.cloud
- Target Version: 4.5.2
- BLACKSTONE Payment Test: £200,000 GBP to IBAN GB13TRWI23080192461400

Generated: 2025-08-30T18:37:34Z

## Force Azure App Service Deployment
This commit forces the Azure App Service workflow to trigger for version 4.5.2 deployment.
Branch: devin/1756579053-force-azure-deployment-4.5.2
