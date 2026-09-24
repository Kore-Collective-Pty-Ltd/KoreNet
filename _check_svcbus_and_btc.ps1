$k = 'C:\Users\BryanMaiden\.kube\kubectl.exe'

# --- Fix 1: Add azure-servicebus-connection-string to korenet-secrets ---
# Try to get from existing env in a running pod that uses it, or check Key Vault
# First check if bitcoin-node or any pod has it in env
Write-Host "=== Checking existing env for servicebus connection string ==="
& $k get deployment acquisition-bond -n default -o "jsonpath={.spec.template.spec.containers[0].env}" 2>&1 | ConvertFrom-Json | Where-Object { $_.name -like "*servicebus*" -or $_.name -like "*ServiceBus*" }

# --- Fix 2: Check bitcoin-node env mappings for AZURE_ vars ---
Write-Host "=== bitcoin-node env vars ==="
& $k get deployment bitcoin-node -n default -o "jsonpath={.spec.template.spec.containers[0].env}" 2>&1 | ConvertFrom-Json | Where-Object { $_.name -like "*AZURE*" -or $_.name -like "*tenant*" -or $_.name -like "*client*" -or $_.name -like "*graph*" }
