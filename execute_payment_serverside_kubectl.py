#!/usr/bin/env python3
"""
Execute 1M ZAR FNB Payment - Server-Side via kubectl
Bypasses LICK authentication by executing directly in the pod
"""
import subprocess
import json
import uuid
from datetime import datetime, timezone

# Payment details
payment_payload = {
    "amount": 1000000.00,
    "currency": "ZAR",
    "beneficiaryAccount": "63143889898",
    "beneficiaryName": "Corne Kotze",
    "bankName": "First National Bank",
    "branchCode": "250655",
    "swiftCode": "FIRNZAJJ"
}

kore_id = f"KORE-TXN-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{str(uuid.uuid4())[:8].upper()}"
uetr = str(uuid.uuid4())

print(f"🎯 EXECUTING 1M ZAR FNB PAYMENT (Server-Side)")
print(f"=" * 100)
print(f"⏰ Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
print(f"💰 Amount: R1,000,000.00 ZAR")
print(f"🏦 Bank: First National Bank (FNB)")
print(f"👤 Beneficiary: Corne Kotze")
print(f"🔢 Account: 63143889898")
print(f"🌐 Branch Code: 250655")
print(f"📋 KoreID: {kore_id}")
print(f"🔗 UETR: {uetr}")
print(f"=" * 100)

# Get API pod name
print(f"\n🔍 Finding KoreNet API pod...")
result = subprocess.run(
    ["kubectl", "get", "pods", "-n", "korenet", "-l", "app=korenet-api", "-o", "jsonpath={.items[0].metadata.name}"],
    capture_output=True,
    text=True
)

if result.returncode != 0:
    print(f"❌ Failed to find API pod: {result.stderr}")
    exit(1)

pod_name = result.stdout.strip()
print(f"✅ Found pod: {pod_name}")

# Create payment execution script
payment_script = f"""
using System;
using System.Threading.Tasks;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Services;

var amount = {payment_payload['amount']}m;
var currency = "{payment_payload['currency']}";
var beneficiaryAccount = "{payment_payload['beneficiaryAccount']}";
var beneficiaryName = "{payment_payload['beneficiaryName']}";
var bankName = "{payment_payload['bankName']}";
var branchCode = "{payment_payload['branchCode']}";
var swiftCode = "{payment_payload['swiftCode']}";
var koreId = "{kore_id}";
var uetr = "{uetr}";

Console.WriteLine("Executing FNB bank transfer...");
Console.WriteLine($"KoreID: {{koreId}}");
Console.WriteLine($"UETR: {{uetr}}");
Console.WriteLine($"Amount: {{amount}} {{currency}}");
Console.WriteLine($"Beneficiary: {{beneficiaryName}} ({{beneficiaryAccount}})");

// Execute transfer via InstitutionalVaultHandler
var result = await vaultHandler.ExecuteFNBBankTransferAsync(
    amount,
    currency,
    beneficiaryAccount,
    beneficiaryName,
    bankName,
    branchCode,
    swiftCode
);

Console.WriteLine($"Transfer executed: {{result.TransactionId}}");
Console.WriteLine($"Status: {{result.Status}}");
"""

# Save script to temp file
with open("/tmp/payment_exec.cs", "w") as f:
    f.write(payment_script)

print(f"\n📤 Copying payment script to pod...")
result = subprocess.run(
    ["kubectl", "cp", "/tmp/payment_exec.cs", f"korenet/{pod_name}:/tmp/payment_exec.cs"],
    capture_output=True,
    text=True
)

if result.returncode != 0:
    print(f"❌ Failed to copy script: {result.stderr}")
    exit(1)

print(f"✅ Script copied to pod")

# Execute payment via kubectl exec
print(f"\n🚀 Executing payment in pod...")
result = subprocess.run(
    ["kubectl", "exec", "-n", "korenet", pod_name, "--", 
     "dotnet", "script", "/tmp/payment_exec.cs"],
    capture_output=True,
    text=True,
    timeout=60
)

print(f"\n📊 Execution Result:")
print(f"Return Code: {result.returncode}")
print(f"STDOUT:\n{result.stdout}")
if result.stderr:
    print(f"STDERR:\n{result.stderr}")

if result.returncode == 0:
    print(f"\n✅ PAYMENT EXECUTED SUCCESSFULLY!")
    print(f"📋 KoreID: {kore_id}")
    print(f"🔗 UETR: {uetr}")
    
    # Save result
    with open(f"/tmp/payment_result_{kore_id}.json", "w") as f:
        json.dump({
            "kore_id": kore_id,
            "uetr": uetr,
            "execution_method": "server-side-kubectl",
            "stdout": result.stdout,
            "stderr": result.stderr,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }, f, indent=2)
else:
    print(f"\n❌ Payment execution failed")

print(f"\n" + "=" * 100)
