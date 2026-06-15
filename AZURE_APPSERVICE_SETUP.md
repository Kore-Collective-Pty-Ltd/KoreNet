# Azure App Service WCF Deployment Setup

## Infrastructure Created

✅ **Resource Group**: `wcf-migrate-rg` (East US 2)  
✅ **App Service Plan**: `wcfmigrateautofix-plan` (S1 Standard tier)  
✅ **App Service**: `wcfmigrateautofix`  
✅ **Staging Slot**: `wcfmigrateautofix-staging`  

### URLs
- **Production**: https://wcfmigrateautofix.azurewebsites.net
- **Staging**: https://wcfmigrateautofix-staging.azurewebsites.net

## GitHub Actions Setup

### Required Secrets

You need to manually add these secrets to the KoreNet GitHub repository:

**Go to**: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/settings/secrets/actions

Add the following secrets:

1. **AZURE_CREDENTIALS**
   ```json
   {
     "clientId": "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288",
     "clientSecret": "w6T8Q~sslHWYof15drNEcOxKTzHgH5UkmwyDvaW6",
     "subscriptionId": "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
     "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c"
   }
   ```

2. **AZURE_WEBAPP_NAME**
   ```
   wcfmigrateautofix
   ```

3. **AZURE_RESOURCE_GROUP**
   ```
   wcf-migrate-rg
   ```

4. **AZURE_CLIENT_ID**
   ```
   ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288
   ```

5. **AZURE_CLIENT_SECRET**
   ```
   w6T8Q~sslHWYof15drNEcOxKTzHgH5UkmwyDvaW6
   ```

6. **AZURE_TENANT_ID**
   ```
   c44685be-fd01-4433-a3b6-c46d3e11b82c
   ```

7. **AZURE_SUBSCRIPTION_ID**
   ```
   5ebb02ce-71f3-409b-91d3-e33bd7352b03
   ```

### Workflow File

The GitHub Actions workflow is already added at `.github/workflows/deploy-wcf-appservice.yml`

The workflow will:
1. Build the WCF application on every push to `main` or `develop`
2. Deploy to staging slot automatically
3. Run health checks on staging
4. Swap to production (only on `main` branch)
5. Validate production deployment

### Manual Deployment

You can also trigger a manual deployment:
1. Go to: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions
2. Select "Deploy WCF to Azure App Service"
3. Click "Run workflow"
4. Choose staging or production

## Azure CLI Commands

### View App Service Status
```bash
az webapp show --name wcfmigrateautofix --resource-group wcf-migrate-rg
```

### View Logs
```bash
az webapp log tail --name wcfmigrateautofix --resource-group wcf-migrate-rg
```

### Manual Slot Swap
```bash
az webapp deployment slot swap \
  --name wcfmigrateautofix \
  --resource-group wcf-migrate-rg \
  --slot staging \
  --target-slot production
```

### Restart App Service
```bash
az webapp restart --name wcfmigrateautofix --resource-group wcf-migrate-rg
```

## Next Steps

1. **Add GitHub Secrets**: Manually add all required secrets to the repository
2. **Push Code**: Commit your WCF application code to trigger the workflow
3. **Monitor Deployment**: Watch the GitHub Actions workflow execute
4. **Test Endpoints**: Verify staging and production URLs are working

## Rollback Procedure

If deployment fails:
```bash
# Swap back to previous version
az webapp deployment slot swap \
  --name wcfmigrateautofix \
  --resource-group wcf-migrate-rg \
  --slot production \
  --target-slot staging
```

## Monitoring

Enable Application Insights (optional):
```bash
az monitor app-insights component create \
  --app wcfmigrateautofix-insights \
  --location eastus2 \
  --resource-group wcf-migrate-rg \
  --application-type web

az webapp config appsettings set \
  --name wcfmigrateautofix \
  --resource-group wcf-migrate-rg \
  --settings APPINSIGHTS_INSTRUMENTATIONKEY=<key>
```

## Cost Estimate

- **App Service Plan S1**: ~$73/month
- **Staging Slot**: Included in plan
- **Total**: ~$73/month

## Support

For issues or questions:
- Check workflow logs in GitHub Actions
- View App Service logs in Azure Portal
- Review deployment history in Azure Portal
