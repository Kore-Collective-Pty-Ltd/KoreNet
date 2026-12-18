param(
  [string]$SubscriptionId = "4a16e4ca-00a5-4b54-b26e-2b8df2adef64",
  [string]$Location = "eastus",
  [string]$Env = "prod",
  [string]$ResourceGroup = "korenetprod",
  [string]$AppConfigName = "appcfg-korenet-ncd-prod"
)

az account set --subscription $SubscriptionId

az group create -n $ResourceGroup -l $Location

# Create App Configuration
az appconfig create -g $ResourceGroup -n $AppConfigName -l $Location --sku standard

# Set policy key (label = env)
$policyJson = Get-Content "../policy/ncd/policy.json" -Raw
az appconfig kv set -n $AppConfigName --key "korenet:policy:ncd" --label $Env --value $policyJson --yes

Write-Host "App Config policy set: korenet:policy:ncd label=$Env"
Write-Host "Next: deploy Logic App (Standard/Consumption) and set APP_CONFIG_POLICY_URL parameter to an accessible policy endpoint."
Write-Host "Recommended: expose App Config via APIM/AAD or use managed identity with a proper connector pattern."
