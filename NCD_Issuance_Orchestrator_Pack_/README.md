# NCD Issuance Orchestrator Pack (AKS + Logic App)

## What this does

This orchestrator pack validates NCD (Negotiable Certificate of Deposit) issuance requests against a strict policy and generates instruction artifacts for treasury operations. The system produces three key outputs:

**Treasury-to-treasury funding instruction** with source restricted to Client local treasury only, ensuring no issuer prefunding is permitted.

**NCD issuance instruction** covering ISIN mode (DEDICATED or COMMON), tranche sizing, currency stack configuration, callability percentage, and suspensive conditions.

**Supplementary certificates** (1-3 at 5% each) for Bryan Wayne Maiden and/or Kore Collective entities.

The system supports delivery methods including intrabank book entry, SWIFT MT540, Clearstream, and Euroclear. It enforces "no issuer prefunding" and only permits allowlisted suspensive conditions.

## Safety Boundary

This system generates instruction packs and audit artifacts only. It does NOT execute bank transfers, force releases, or bypass any bank controls. All actual fund movements require separate authorization through proper banking channels.

## Repository Structure

```
NCD_Issuance_Orchestrator_Pack/
├── policy/ncd/
│   ├── policy.yaml          # Canonical NCD policy (YAML format)
│   └── policy.json          # Canonical NCD policy (JSON format)
├── k8s/
│   ├── configmap-ncd-policy.yaml      # ConfigMap for AKS/Sentinel
│   └── sentinel-deployment-patch.yaml  # Deployment patch for Sentinel
├── logicapp/
│   └── definition.json      # Azure Logic App workflow definition
├── templates/
│   ├── ncd-immediately-callable.json  # Template for immediately callable NCDs (0% interest, holder call right)
│   ├── ncd-coupon-bearing.json        # Template for coupon-bearing NCDs (with interest rate and term sheet)
│   └── ncd-zero-coupon.json           # Template for zero-coupon NCDs (0% interest, bullet payment)
├── scripts/
│   ├── deploy-azure.ps1     # Azure deployment (App Config + policy)
│   ├── deploy-aks.ps1       # AKS deployment (ConfigMap)
│   └── call-ncd-orchestrator.ps1  # Caller script for Logic App
├── examples/
│   ├── payloads/
│   │   ├── example1.json    # IMMEDIATELY_CALLABLE: EUR 500M, holder call right, England & Wales law
│   │   ├── example2.json    # COUPON_BEARING: Barclays EUR 500M, 5% annual interest, 5-year term
│   │   └── example3.json    # ZERO_COUPON: Absa EUR 500M, 0% interest, bullet payment, SA law
│   └── krpt/
│       ├── trigger-template.json   # KRPT trigger template
│       ├── trigger-example1.json   # Trigger with example1 payload
│       ├── trigger-example2.json   # Trigger with example2 payload
│       └── trigger-example3.json   # Trigger with example3 payload
└── README.md
```

## Prerequisites

Before deploying, ensure you have the following environment variables or parameters ready:

| Variable | Description | Example |
|----------|-------------|---------|
| AZ_SUBSCRIPTION_ID | Azure subscription ID | xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx |
| AZ_TENANT_ID | Azure tenant ID | xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx |
| AZ_LOCATION | Azure region | southafricanorth |
| ENV | Environment label | prod |
| RG_NAME | Resource group name | rg-korenet-ncd-prod |
| AKS_CLUSTER_NAME | AKS cluster name | akskoreneet |
| AKS_NAMESPACE | Kubernetes namespace | korenet |
| APP_CONFIG_NAME | Azure App Configuration name | appcfg-korenet-prod |
| LOGIC_APP_NAME | Logic App name | la-ncd-issuance-orchestrator-prod |
| STORAGE_ACCOUNT_NAME | Storage account for Logic App | stkorenetncprod |
| KEY_VAULT_NAME | Key Vault for secrets (optional) | korenet-kv |

## Deploy

### AKS (Sentinel Policy)

Deploy the NCD policy as a ConfigMap for Sentinel runtime validation:

```powershell
# Navigate to the pack directory
cd NCD_Issuance_Orchestrator_Pack

# Run the AKS deployment script
pwsh scripts/deploy-aks.ps1 -Namespace korenet
```

This will create the `ncd-policy` ConfigMap in the `korenet` namespace. Then patch the Sentinel deployment to mount the policy:

```bash
kubectl apply -f k8s/configmap-ncd-policy.yaml
kubectl patch deployment sentinel -n korenet --patch-file k8s/sentinel-deployment-patch.yaml
```

Alternatively, use kustomize or Helm to manage the patch.

### Azure (Logic App Policy)

Deploy the policy to Azure App Configuration for Logic App runtime validation:

```powershell
# Set your subscription
$env:AZ_SUBSCRIPTION_ID = "your-subscription-id"

# Run the Azure deployment script
pwsh scripts/deploy-azure.ps1 `
  -SubscriptionId $env:AZ_SUBSCRIPTION_ID `
  -Location "southafricanorth" `
  -Env "prod" `
  -ResourceGroup "rg-korenet-ncd-prod" `
  -AppConfigName "appcfg-korenet-prod"
```

After running the script, deploy the Logic App using the definition in `logicapp/definition.json`. Configure the Logic App parameter `APP_CONFIG_POLICY_URL` to point to an accessible endpoint that returns the policy JSON.

**Recommended**: Expose App Config via Azure API Management (APIM) with AAD authentication, or use a managed identity with the App Configuration connector pattern.

## Production Deployment Status

The NCD Issuance Orchestrator is deployed to production with the following endpoints:

**Azure App Configuration**: `https://appcfg-korenet-ncd-prod.azconfig.io`
- Policy Key: `korenet:policy:ncd`
- Label: `prod`

**Logic App Endpoint**: `https://prod-90.eastus.logic.azure.com:443/workflows/4307cf29ad58464d8edf5f72b6760995/triggers/manual/paths/invoke`

**Resource Group**: `korenetprod`
**Region**: `eastus`

## Run (Manual)

Invoke the Logic App directly using the caller script:

```powershell
# Production orchestration run (uses config/production.json endpoint by default)
pwsh scripts/call-ncd-orchestrator.ps1 `
  -Environment "production" `
  -PayloadFile "examples/payloads/example1.json" `
  -OutFile "response-example1.json"
```

Or pass endpoint explicitly:

```powershell
pwsh scripts/call-ncd-orchestrator.ps1 `
  -Endpoint "https://prod-90.eastus.logic.azure.com:443/workflows/4307cf29ad58464d8edf5f72b6760995/triggers/manual/paths/invoke?api-version=2019-05-01&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=mrFVJ_9QQoPri9N0N-_m9YoIMTsE_q_PdVepiLuq56g" `
  -PayloadFile "examples/payloads/example1.json" `
  -OutFile "response-example1.json"
```

The script will:
1. Generate a correlation ID (or use the one you provide)
2. POST the payload to the Logic App endpoint
3. Retry up to 3 times with exponential backoff on failure
4. Save the response to the specified output file

## Run (Sentinel)

For production use via Sentinel/KRPT triggers:

1. Use the trigger files in `examples/krpt/trigger-example*.json`
2. Sentinel validates the request against the mounted `policy.yaml`
3. TWO_PERSON approvals are required (configured in the trigger)
4. LICK signing is required via `https://lick.korenet.cloud`
5. Sentinel executes HTTP POST to the Logic App
6. The returned instruction pack is archived for audit

Example trigger submission:
```bash
# Submit trigger to Sentinel
curl -X POST https://sentinel.korenet.cloud/api/krpt/submit \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $SENTINEL_TOKEN" \
  -d @examples/krpt/trigger-example1.json
```

## Policy Overview

The NCD policy enforces the following constraints:

**NCD Parameters**: 30-day default tenor, 100% immediate callable by default, 1-3 supplementary certificates at 5% each.

**ISIN Modes**: DEDICATED (unique ISIN per issuance) or COMMON (shared ISIN with tranche allocation).

**Currencies**: USD, EUR, GBP, ZAR allowed for issuing and callable currencies. FX reference rates: WM_REUTERS, ECB_FIX, FED_FIX.

**Funding Rails**: INTRABANK_TREASURY_JOURNAL, SWIFT_MT202_COV, SWIFT_MT103_TREASURY. Source restricted to CLIENT_LOCAL_TREASURY_ONLY. Issuer prefunding is forbidden.

**Delivery Methods**: INTRABANK_BOOK_ENTRY, SWIFT_MT540, CLEARSTREAM, EUROCLEAR.

**Suspensive Conditions Allowed**: DELIVERY_CONFIRMED, ISIN_ACTIVATED, KYC_AML_ON_FILE_STANDARD_CLEARANCE_ONLY.

**Suspensive Conditions Excluded**: ISSUER_LIQUIDITY_OPTIMIZATION, POST_ISSUANCE_CREDIT_COMMITTEE, MARKET_CONDITIONS, PROGRAM_LEVEL_HOLDS, ROLL_OR_CONVERSION_REQUIREMENTS.

**Sentinel Controls**: TWO_PERSON approval mode required, LICK signing required, immutable audit trail.

## Certificate Types

The orchestrator supports three types of NCD certificates, each with specific legal verbiage and terms:

### IMMEDIATELY_CALLABLE

For NCDs where the holder has an immediate call right at any time. Key characteristics:
- Interest rate: 0% (no interest accrues)
- Holder may demand immediate repayment at any time without notice
- Upon call, issuer pays full principal plus any accrued interest
- Transferable by endorsement and delivery
- No restrictions on assignment or transfer by issuer
- Governed by England and Wales law (default)

Use this type when the holder needs maximum flexibility to call the certificate at any time.

### COUPON_BEARING

For NCDs with a fixed interest rate paid periodically. Key characteristics:
- Interest rate: Specified percentage per annum (e.g., 5%)
- Interest paid annually, semi-annually, or quarterly in arrears
- No early redemption unless required by law
- Principal repaid at maturity (bullet payment)
- Senior, unsecured, unsubordinated obligation
- Includes full Term Sheet with all commercial terms

Use this type for standard fixed-income NCDs with regular coupon payments.

### ZERO_COUPON

For NCDs with no interest payments (Absa-style). Key characteristics:
- Interest rate: 0% per annum (zero-coupon)
- No interest payments during the term
- Principal repaid in single bullet payment at maturity
- No early redemption unless required by law
- Senior, unsecured, unsubordinated obligation
- Governed by Republic of South Africa law (default for Absa)

Use this type for zero-coupon instruments where the return is implicit in the discount to face value.

## Example Scenarios

**Example 1** (example1.json): IMMEDIATELY_CALLABLE - Standard Bank ZA issuing EUR 500M NCD with holder call right, DEDICATED ISIN, SWIFT MT540 delivery to MERLE THOMAS, governed by England and Wales law, 2 supplementary certificates.

**Example 2** (example2.json): COUPON_BEARING - Barclays Bank Plc issuing EUR 500M NCD with 5% annual interest, 5-year term, DEDICATED ISIN, Euroclear delivery, governed by England and Wales law, 1 supplementary certificate.

**Example 3** (example3.json): ZERO_COUPON - Absa Bank Limited issuing EUR 500M NCD with 0% interest, 5-year term, bullet payment at maturity, DEDICATED ISIN, Clearstream delivery, governed by Republic of South Africa law, 3 supplementary certificates.

## Troubleshooting

**Logic App returns 400**: Check that required fields are present in the payload. If ISIN_MODE=COMMON, both COMMON_ISIN and TRANCHE_ALLOCATION_ID are required.

**Policy not loading**: Verify APP_CONFIG_POLICY_URL parameter is set correctly and the endpoint is accessible. Check App Configuration key `korenet:policy:ncd` with the correct label.

**Sentinel validation fails**: Ensure the ConfigMap is applied and the Sentinel deployment is patched to mount `/etc/korenet/policy/policy.yaml`.

**LICK signing fails**: Verify the LICK endpoint `https://lick.korenet.cloud` is accessible and the signing policy is configured.

## Security Notes

Secrets are never stored in ConfigMap or App Configuration. Use Azure Key Vault for any sensitive data and reference secrets via Key Vault references in the payload or Logic App parameters.

All operations generate audit metadata but do not execute actual bank transfers. The instruction packs must be processed through proper banking channels with appropriate authorization.
