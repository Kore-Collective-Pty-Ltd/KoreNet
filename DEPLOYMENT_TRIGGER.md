# AKS Deployment Trigger for Version 4.5.2

This file triggers AKS deployment to apply version 4.5.2 with all decimal/double type conversion fixes to production.

## Merged Fixes Status
- PR #456: ✅ Merged successfully - Fixed TransferHandler.cs line 1983
- PR #457: ✅ Merged successfully - Fixed VaultHandler.cs line 1228 and TransferHandler.cs line 183  
- PR #458: ✅ Merged successfully - Fixed TransferHandler.cs line 113
- PR #460: ✅ Merged successfully - Comprehensive decimal/double fixes with BalanceTypeConverter
- PR #462: ✅ Merged successfully - RabbitMQ configuration fixes
- PR #473: ✅ Merged successfully - Version update to 4.5.2
- PR #477: ✅ Merged successfully - Fixed hardcoded version numbers in Program.cs

## Current Status
- Azure App Service deployment is in progress (build step running)
- All Helm charts updated to version 4.5.2
- Need to trigger AKS deployment workflow for production

## AKS Deployment Target
- Platform: Azure Kubernetes Service (AKS)
- Cluster: akskoreneet
- Resource Group: korenetprod
- Namespace: korenet
- Helm Chart: Infrastructure/helm/korenet-umbrella/
- Container Registry: korenetsacr.azurecr.io
- Image Tag: 4.5.2

## Services to Deploy (39 total)
All KoreNet services with version 4.5.2 container images

## Verification Steps
1. Monitor GitHub Actions "Build and Push KoreNet Containers" workflow
2. Verify container images pushed to korenetsacr.azurecr.io with 4.5.2 tags
3. Deploy to AKS using "Deploy to Kubernetes" workflow
4. Verify production API at https://api.korenet.cloud reports version 4.5.2
5. Test BLACKSTONE payment: £200,000 GBP to IBAN GB13TRWI23080192461400

Generated: 2025-08-30T19:38:52Z

## Trigger AKS Deployment
This commit triggers the AKS deployment workflow for version 4.5.2.
Branch: devin/1756582732-trigger-aks-deployment-4.5.2
